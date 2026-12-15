#!/usr/bin/env python3
"""Build a parametric FreeCAD 1.1.4 reference model of the Japanese-style timber-frame garage.

Source: /Users/Will/Documents/SketchUp/AutoSave_garage japanese style.skp
Run headless:
    /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd probes/freecad-models/garage-japanese-style/build.py
Render GUI screenshot:
    python3 tools/freecad_probe.py --gui probes/freecad-models/garage-japanese-style/preview.png \
        probes/freecad-models/garage-japanese-style/build.py -- --no-verify
"""

import math
import os
import sys
from pathlib import Path

import FreeCAD as App
import Part
import Sketcher

HERE = Path(__file__).resolve().parent
OUT_FCSTD = HERE / "garage-japanese-style.FCStd"


def _add_rect(sketch, x0, y0, x1, y1, construction=False):
    """Add an axis-aligned rectangle to a Sketcher sketch and return its 4 geo indices."""
    p0 = App.Vector(x0, y0, 0)
    p1 = App.Vector(x1, y0, 0)
    p2 = App.Vector(x1, y1, 0)
    p3 = App.Vector(x0, y1, 0)
    g0 = sketch.addGeometry(Part.LineSegment(p0, p1), construction)
    g1 = sketch.addGeometry(Part.LineSegment(p1, p2), construction)
    g2 = sketch.addGeometry(Part.LineSegment(p2, p3), construction)
    g3 = sketch.addGeometry(Part.LineSegment(p3, p0), construction)
    sketch.addConstraint(Sketcher.Constraint("Coincident", g0, 2, g1, 1))
    sketch.addConstraint(Sketcher.Constraint("Coincident", g1, 2, g2, 1))
    sketch.addConstraint(Sketcher.Constraint("Coincident", g2, 2, g3, 1))
    sketch.addConstraint(Sketcher.Constraint("Coincident", g3, 2, g0, 1))
    sketch.addConstraint(Sketcher.Constraint("Horizontal", g0))
    sketch.addConstraint(Sketcher.Constraint("Horizontal", g2))
    sketch.addConstraint(Sketcher.Constraint("Vertical", g1))
    sketch.addConstraint(Sketcher.Constraint("Vertical", g3))
    return g0, g1, g2, g3


def _make_body(doc, name, color=None):
    body = doc.addObject("PartDesign::Body", name)
    if App.GuiUp and color is not None:
        body.ViewObject.ShapeColor = color
    return body


def _make_link(doc, name, target, color=None):
    link = doc.addObject("App::Link", name)
    link.LinkedObject = target
    if App.GuiUp and color is not None:
        link.ViewObject.OverrideMaterial = True
        link.ViewObject.ShapeMaterial.DiffuseColor = color
    return link


def _set_color(obj, color):
    if App.GuiUp and hasattr(obj, "ViewObject") and obj.ViewObject is not None:
        if hasattr(obj.ViewObject, "ShapeColor"):
            obj.ViewObject.ShapeColor = color


def build_model():
    doc = App.newDocument("GarageJapaneseStyle")

    # Colors (warm cedar/fir timbers, darker structural beams, muted garage door)
    COL_POST = (0.76, 0.56, 0.34)
    COL_PLATE = (0.72, 0.50, 0.28)
    COL_LOG = (0.64, 0.42, 0.22)
    COL_BEAM = (0.70, 0.52, 0.32)
    COL_RIDGE = (0.68, 0.46, 0.26)
    COL_QUEEN = (0.80, 0.62, 0.40)
    COL_HEADER = (0.65, 0.48, 0.30)
    COL_DOOR = (0.78, 0.80, 0.82)

    # ------------------------------------------------------------------
    # 1. App::VarSet driving parameters (exact SketchUp imperial dims in mm)
    # ------------------------------------------------------------------
    params = doc.addObject("App::VarSet", "Parameters")
    var_specs = [
        ("App::PropertyLength", "BuildingLength", "Structure", 6705.6, "22 ft overall length (X)"),
        ("App::PropertyLength", "BuildingWidth", "Structure", 4267.2, "14 ft overall width (Y)"),
        ("App::PropertyLength", "WallHeight", "Structure", 2311.4, "91 in top of wall plate (Z)"),
        ("App::PropertyFloat", "RoofPitch", "Roof", 1.0 / 3.0, "4:12 roof slope (rise/run)"),
        ("App::PropertyLength", "PostSize", "Timbers", 139.7, "5.5 in square post (6x6)"),
        ("App::PropertyLength", "PlateHeight", "Timbers", 190.5, "7.5 in top plate height"),
        ("App::PropertyLength", "TenonHeight", "Joinery", 101.6, "4.0 in tenon height"),
        ("App::PropertyLength", "TenonWidth", "Joinery", 114.3, "4.5 in tenon width"),
        ("App::PropertyLength", "TenonThickness", "Joinery", 38.1, "1.5 in tenon thickness"),
        ("App::PropertyLength", "PegDiameter", "Joinery", 25.4, "1.0 in drawbore peg hole"),
        ("App::PropertyLength", "LogBeamWidth", "Timbers", 165.0, "Hexagonal log beam width"),
        ("App::PropertyLength", "LogBeamHeight", "Timbers", 190.5, "7.5 in log beam height"),
        ("App::PropertyLength", "CeilingBeamHeight", "Timbers", 149.8, "Ceiling beam depth"),
        ("App::PropertyLength", "RidgeSize", "Roof", 139.7, "5.5 in ridge & purlin square"),
        ("App::PropertyLength", "PurlinYOffset", "Roof", 1072.35, "Front wall to purlin center"),
        ("App::PropertyLength", "QueenPostSize", "Roof", 101.6, "4.0 in square queen post"),
        ("App::PropertyLength", "DoorWidth", "GarageDoor", 3352.8, "11 ft garage door width"),
        ("App::PropertyLength", "DoorHeight", "GarageDoor", 2133.6, "7 ft garage door height"),
        ("App::PropertyLength", "DoorThickness", "GarageDoor", 76.2, "3.0 in garage door panel"),
        ("App::PropertyLength", "DoorHeaderWidth", "GarageDoor", 88.9, "3.5 in garage door header"),
        ("App::PropertyLength", "DoorHeaderHeight", "GarageDoor", 177.8, "7.0 in garage door header"),
        ("App::PropertyLength", "DoorYOffset", "GarageDoor", 457.2, "18 in from front wall to door"),
        # Proportional bay ratios along BuildingLength (derived from SketchUp positions)
        ("App::PropertyFloat", "Bay2Ratio", "Bays", 1711.35 / 6705.6, "Bay 2 center ratio"),
        ("App::PropertyFloat", "Bay3Ratio", "Bays", 3352.75 / 6705.6, "Bay 3 (center) ratio"),
        ("App::PropertyFloat", "Bay4Ratio", "Bays", 4603.75 / 6705.6, "Bay 4 center ratio"),
        ("App::PropertyFloat", "Bay5Ratio", "Bays", 5556.25 / 6705.6, "Bay 5 center ratio"),
    ]
    for ptype, pname, group, val, tip in var_specs:
        params.addProperty(ptype, pname, group, tip)
        setattr(params, pname, val)

    # ------------------------------------------------------------------
    # 2. Master Sketches (Plan + Roof Profile)
    # ------------------------------------------------------------------
    master_plan = doc.addObject("Sketcher::SketchObject", "MasterPlan")
    g0, g1, g2, g3 = _add_rect(master_plan, 0, 0, 6705.6, 4267.2)
    master_plan.addConstraint(Sketcher.Constraint("Coincident", g0, 1, -1, 1))
    c_len = master_plan.addConstraint(Sketcher.Constraint("DistanceX", g0, 1, g0, 2, 6705.6))
    c_wid = master_plan.addConstraint(Sketcher.Constraint("DistanceY", g1, 1, g1, 2, 4267.2))
    master_plan.setExpression(f"Constraints[{c_len}]", "Parameters.BuildingLength")
    master_plan.setExpression(f"Constraints[{c_wid}]", "Parameters.BuildingWidth")
    # Ridge centerline (construction)
    g_ridge = master_plan.addGeometry(
        Part.LineSegment(App.Vector(0, 2133.6, 0), App.Vector(6705.6, 2133.6, 0)), True
    )
    master_plan.addConstraint(Sketcher.Constraint("Horizontal", g_ridge))
    master_plan.addConstraint(Sketcher.Constraint("PointOnObject", g_ridge, 1, g3))
    master_plan.addConstraint(Sketcher.Constraint("PointOnObject", g_ridge, 2, g1))
    c_ry = master_plan.addConstraint(Sketcher.Constraint("DistanceY", g0, 1, g_ridge, 1, 2133.6))
    master_plan.setExpression(f"Constraints[{c_ry}]", "Parameters.BuildingWidth / 2")

    master_roof = doc.addObject("Sketcher::SketchObject", "MasterRoofProfile")
    master_roof.Placement = App.Placement(
        App.Vector(0, 0, 0), App.Rotation(App.Vector(1, 1, 1), 120)
    )  # YZ plane (local X = global Y, local Y = global Z)
    # Triangle: (0, WallHeight) -> (BuildingWidth/2, WallHeight) -> (BuildingWidth/2, WallHeight + rise)
    r_base = master_roof.addGeometry(
        Part.LineSegment(App.Vector(0, 2311.4, 0), App.Vector(2133.6, 2311.4, 0)), False
    )
    r_vert = master_roof.addGeometry(
        Part.LineSegment(App.Vector(2133.6, 2311.4, 0), App.Vector(2133.6, 3022.6, 0)), False
    )
    r_hyp = master_roof.addGeometry(
        Part.LineSegment(App.Vector(2133.6, 3022.6, 0), App.Vector(0, 2311.4, 0)), False
    )
    master_roof.addConstraint(Sketcher.Constraint("Coincident", r_base, 2, r_vert, 1))
    master_roof.addConstraint(Sketcher.Constraint("Coincident", r_vert, 2, r_hyp, 1))
    master_roof.addConstraint(Sketcher.Constraint("Coincident", r_hyp, 2, r_base, 1))
    master_roof.addConstraint(Sketcher.Constraint("Horizontal", r_base))
    master_roof.addConstraint(Sketcher.Constraint("Vertical", r_vert))
    c_rx = master_roof.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, r_base, 1, 0))
    c_rz = master_roof.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, r_base, 1, 2311.4))
    c_rrun = master_roof.addConstraint(Sketcher.Constraint("DistanceX", r_base, 1, r_base, 2, 2133.6))
    c_rrise = master_roof.addConstraint(Sketcher.Constraint("DistanceY", r_vert, 1, r_vert, 2, 711.2))
    master_roof.setExpression(f"Constraints[{c_rx}]", "0 mm")
    master_roof.setExpression(f"Constraints[{c_rz}]", "Parameters.WallHeight")
    master_roof.setExpression(f"Constraints[{c_rrun}]", "Parameters.BuildingWidth / 2")
    master_roof.setExpression(f"Constraints[{c_rrise}]", "Parameters.BuildingWidth / 2 * Parameters.RoofPitch")

    # ------------------------------------------------------------------
    # 3. Post Template (6x6 shaft + 1.5x4.5x4 tenon + 1" peg hole) + 7 Links
    # ------------------------------------------------------------------
    post_body = _make_body(doc, "PostTemplate", COL_POST)
    post_sk = post_body.newObject("Sketcher::SketchObject", "PostShaftSketch")
    post_sk.AttachmentSupport = [(post_body.Origin.OriginFeatures[3], "")]  # XY_Plane
    post_sk.MapMode = "FlatFace"
    pg0, pg1, pg2, pg3 = _add_rect(post_sk, 0, 0, 139.7, 139.7)
    post_sk.addConstraint(Sketcher.Constraint("Coincident", pg0, 1, -1, 1))
    pc_w = post_sk.addConstraint(Sketcher.Constraint("DistanceX", pg0, 1, pg0, 2, 139.7))
    pc_d = post_sk.addConstraint(Sketcher.Constraint("DistanceY", pg1, 1, pg1, 2, 139.7))
    post_sk.setExpression(f"Constraints[{pc_w}]", "Parameters.PostSize")
    post_sk.setExpression(f"Constraints[{pc_d}]", "Parameters.PostSize")

    post_pad = post_body.newObject("PartDesign::Pad", "PostShaftPad")
    post_pad.Profile = post_sk
    post_pad.Length = 2120.9
    post_pad.setExpression("Length", "Parameters.WallHeight - Parameters.PlateHeight")

    tenon_sk = post_body.newObject("Sketcher::SketchObject", "TenonSketch")
    tenon_sk.AttachmentSupport = [(post_body.Origin.OriginFeatures[3], "")]
    tenon_sk.MapMode = "FlatFace"
    tenon_sk.setExpression("AttachmentOffset.Base.z", "Parameters.WallHeight - Parameters.PlateHeight")
    tg0, tg1, tg2, tg3 = _add_rect(tenon_sk, 12.7, 50.8, 127.0, 88.9)
    tc_ox = tenon_sk.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, tg0, 1, 12.7))
    tc_oy = tenon_sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, tg0, 1, 50.8))
    tc_w = tenon_sk.addConstraint(Sketcher.Constraint("DistanceX", tg0, 1, tg0, 2, 114.3))
    tc_t = tenon_sk.addConstraint(Sketcher.Constraint("DistanceY", tg1, 1, tg1, 2, 38.1))
    tenon_sk.setExpression(f"Constraints[{tc_ox}]", "(Parameters.PostSize - Parameters.TenonWidth) / 2")
    tenon_sk.setExpression(f"Constraints[{tc_oy}]", "(Parameters.PostSize - Parameters.TenonThickness) / 2")
    tenon_sk.setExpression(f"Constraints[{tc_w}]", "Parameters.TenonWidth")
    tenon_sk.setExpression(f"Constraints[{tc_t}]", "Parameters.TenonThickness")

    tenon_pad = post_body.newObject("PartDesign::Pad", "TenonPad")
    tenon_pad.Profile = tenon_sk
    tenon_pad.Length = 101.6
    tenon_pad.setExpression("Length", "Parameters.TenonHeight")

    # 1" drawbore peg hole through the tenon on XZ_Plane
    peg_sk = post_body.newObject("Sketcher::SketchObject", "PegHoleSketch")
    peg_sk.AttachmentSupport = [(post_body.Origin.OriginFeatures[4], "")]  # XZ_Plane
    peg_sk.MapMode = "FlatFace"
    peg_c = peg_sk.addGeometry(Part.Circle(App.Vector(69.85, 2159.0, 0), App.Vector(0, 0, 1), 12.7), False)
    pc_x = peg_sk.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, peg_c, 3, 69.85))
    pc_z = peg_sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, peg_c, 3, 2159.0))
    pc_r = peg_sk.addConstraint(Sketcher.Constraint("Radius", peg_c, 12.7))
    peg_sk.setExpression(f"Constraints[{pc_x}]", "Parameters.PostSize / 2")
    peg_sk.setExpression(f"Constraints[{pc_z}]", "Parameters.WallHeight - Parameters.PlateHeight + 38.1 mm")
    peg_sk.setExpression(f"Constraints[{pc_r}]", "Parameters.PegDiameter / 2")

    peg_pkt = post_body.newObject("PartDesign::Pocket", "PegHolePocket")
    peg_pkt.Profile = peg_sk
    peg_pkt.Type = "ThroughAll"
    peg_pkt.SideType = "Symmetric"

    post_specs = [
        ("Post_1_FrontLeft", "0 mm", "0 mm"),
        ("Post_2_Bay1", "Parameters.BuildingLength * Parameters.Bay2Ratio - Parameters.PostSize / 2", "0 mm"),
        ("Post_3_Center", "Parameters.BuildingLength * Parameters.Bay3Ratio - Parameters.PostSize / 2", "0 mm"),
        ("Post_4_Bay3", "Parameters.BuildingLength * Parameters.Bay4Ratio - Parameters.PostSize / 2", "0 mm"),
        ("Post_5_Bay4", "Parameters.BuildingLength * Parameters.Bay5Ratio - Parameters.PostSize / 2", "0 mm"),
        ("Post_6_FrontRight", "Parameters.BuildingLength - Parameters.PostSize", "0 mm"),
        ("Post_7_DoorJamb", "Parameters.BuildingLength - Parameters.PostSize", "Parameters.DoorYOffset - Parameters.PostSize"),
    ]
    post_links = []
    for idx, (pname, expr_x, expr_y) in enumerate(post_specs):
        if idx == 0:
            post_body.setExpression("Placement.Base.x", expr_x)
            post_body.setExpression("Placement.Base.y", expr_y)
        else:
            lnk = _make_link(doc, pname, post_body, COL_POST)
            lnk.setExpression("Placement.Base.x", expr_x)
            lnk.setExpression("Placement.Base.y", expr_y)
            post_links.append(lnk)

    # ------------------------------------------------------------------
    # 4. Wall Plate (runs along front wall X=0 .. BuildingLength - PostSize)
    # ------------------------------------------------------------------
    plate_body = _make_body(doc, "WallPlate", COL_PLATE)
    plate_sk = plate_body.newObject("Sketcher::SketchObject", "PlateSketch")
    plate_sk.AttachmentSupport = [(plate_body.Origin.OriginFeatures[3], "")]
    plate_sk.MapMode = "FlatFace"
    plg0, plg1, plg2, plg3 = _add_rect(plate_sk, 0, 0, 6565.9, 139.7)
    plate_sk.addConstraint(Sketcher.Constraint("Coincident", plg0, 1, -1, 1))
    plc_l = plate_sk.addConstraint(Sketcher.Constraint("DistanceX", plg0, 1, plg0, 2, 6565.9))
    plc_w = plate_sk.addConstraint(Sketcher.Constraint("DistanceY", plg1, 1, plg1, 2, 139.7))
    plate_sk.setExpression(f"Constraints[{plc_l}]", "Parameters.BuildingLength - Parameters.PostSize")
    plate_sk.setExpression(f"Constraints[{plc_w}]", "Parameters.PostSize")

    plate_pad = plate_body.newObject("PartDesign::Pad", "PlatePad")
    plate_pad.Profile = plate_sk
    plate_pad.Length = 190.5
    plate_pad.setExpression("Length", "Parameters.PlateHeight")
    plate_body.setExpression("Placement.Base.z", "Parameters.WallHeight - Parameters.PlateHeight")

    # ------------------------------------------------------------------
    # 5. Hexagonal Log Beams (2x) and Ceiling Beams (2x)
    # ------------------------------------------------------------------
    log_body = _make_body(doc, "LogBeam_1", COL_LOG)
    log_sk = log_body.newObject("Sketcher::SketchObject", "LogHexSketch")
    log_sk.AttachmentSupport = [(log_body.Origin.OriginFeatures[4], "")]  # XZ_Plane
    log_sk.MapMode = "FlatFace"
    # 6-sided log profile: (w/2, 0), (w, h/4), (w, 3h/4), (w/2, h), (0, 3h/4), (0, h/4)
    w, h = 165.0, 190.5
    pts = [
        App.Vector(w / 2, 0, 0),
        App.Vector(w, h * 0.25, 0),
        App.Vector(w, h * 0.75, 0),
        App.Vector(w / 2, h, 0),
        App.Vector(0, h * 0.75, 0),
        App.Vector(0, h * 0.25, 0),
    ]
    l_segs = []
    for i in range(6):
        l_segs.append(log_sk.addGeometry(Part.LineSegment(pts[i], pts[(i + 1) % 6]), False))
    for i in range(6):
        log_sk.addConstraint(Sketcher.Constraint("Coincident", l_segs[i], 2, l_segs[(i + 1) % 6], 1))
    log_sk.addConstraint(Sketcher.Constraint("Vertical", l_segs[1]))
    log_sk.addConstraint(Sketcher.Constraint("Vertical", l_segs[4]))
    log_sk.addConstraint(Sketcher.Constraint("PointOnObject", l_segs[0], 1, -1))
    log_sk.addConstraint(Sketcher.Constraint("PointOnObject", l_segs[4], 2, -2))
    lc_w = log_sk.addConstraint(Sketcher.Constraint("DistanceX", l_segs[4], 2, l_segs[1], 1, w))
    lc_h = log_sk.addConstraint(Sketcher.Constraint("DistanceY", l_segs[0], 1, l_segs[2], 2, h))
    lc_s1 = log_sk.addConstraint(Sketcher.Constraint("DistanceY", l_segs[1], 1, l_segs[1], 2, h * 0.5))
    lc_s2 = log_sk.addConstraint(Sketcher.Constraint("DistanceY", l_segs[4], 2, l_segs[4], 1, h * 0.5))
    lc_b = log_sk.addConstraint(Sketcher.Constraint("DistanceY", l_segs[0], 1, l_segs[1], 1, h * 0.25))
    lc_m = log_sk.addConstraint(Sketcher.Constraint("DistanceX", l_segs[4], 2, l_segs[0], 1, w * 0.5))
    log_sk.setExpression(f"Constraints[{lc_w}]", "Parameters.LogBeamWidth")
    log_sk.setExpression(f"Constraints[{lc_h}]", "Parameters.LogBeamHeight")
    log_sk.setExpression(f"Constraints[{lc_s1}]", "Parameters.LogBeamHeight * 0.5")
    log_sk.setExpression(f"Constraints[{lc_s2}]", "Parameters.LogBeamHeight * 0.5")
    log_sk.setExpression(f"Constraints[{lc_b}]", "Parameters.LogBeamHeight * 0.25")
    log_sk.setExpression(f"Constraints[{lc_m}]", "Parameters.LogBeamWidth / 2")

    log_pad = log_body.newObject("PartDesign::Pad", "LogBeamPad")
    log_pad.Profile = log_sk
    log_pad.Reversed = True  # XZ_Plane normal is -Y; Reversed pads in +Y
    log_pad.Length = 4127.5
    log_pad.setExpression("Length", "Parameters.BuildingWidth - Parameters.PostSize")
    log_body.setExpression("Placement.Base.x", "Parameters.BuildingLength * Parameters.Bay2Ratio - Parameters.LogBeamWidth / 2")
    log_body.setExpression("Placement.Base.y", "Parameters.PostSize")
    log_body.setExpression("Placement.Base.z", "Parameters.WallHeight - 95.3 mm")

    log_link = _make_link(doc, "LogBeam_2", log_body, COL_LOG)
    log_link.setExpression("Placement.Base.x", "Parameters.BuildingLength * Parameters.Bay3Ratio - Parameters.LogBeamWidth / 2")
    log_link.setExpression("Placement.Base.y", "Parameters.PostSize")
    log_link.setExpression("Placement.Base.z", "Parameters.WallHeight - 95.3 mm")

    # Ceiling Beams (2x)
    cbeam_body = _make_body(doc, "CeilingBeam_1", COL_BEAM)
    cbeam_sk = cbeam_body.newObject("Sketcher::SketchObject", "CeilingBeamSketch")
    cbeam_sk.AttachmentSupport = [(cbeam_body.Origin.OriginFeatures[4], "")]  # XZ_Plane
    cbeam_sk.MapMode = "FlatFace"
    cbg0, cbg1, cbg2, cbg3 = _add_rect(cbeam_sk, 0, 0, 139.7, 149.8)
    cbeam_sk.addConstraint(Sketcher.Constraint("Coincident", cbg0, 1, -1, 1))
    cbc_w = cbeam_sk.addConstraint(Sketcher.Constraint("DistanceX", cbg0, 1, cbg0, 2, 139.7))
    cbc_h = cbeam_sk.addConstraint(Sketcher.Constraint("DistanceY", cbg1, 1, cbg1, 2, 149.8))
    cbeam_sk.setExpression(f"Constraints[{cbc_w}]", "Parameters.PostSize")
    cbeam_sk.setExpression(f"Constraints[{cbc_h}]", "Parameters.CeilingBeamHeight")

    cbeam_pad = cbeam_body.newObject("PartDesign::Pad", "CeilingBeamPad")
    cbeam_pad.Profile = cbeam_sk
    cbeam_pad.Reversed = True
    cbeam_pad.Length = 4127.5
    cbeam_pad.setExpression("Length", "Parameters.BuildingWidth - Parameters.PostSize")
    cbeam_body.setExpression("Placement.Base.x", "Parameters.BuildingLength * Parameters.Bay4Ratio - Parameters.PostSize / 2")
    cbeam_body.setExpression("Placement.Base.y", "Parameters.PostSize")
    cbeam_body.setExpression("Placement.Base.z", "Parameters.WallHeight - Parameters.CeilingBeamHeight")

    cbeam_link = _make_link(doc, "CeilingBeam_2", cbeam_body, COL_BEAM)
    cbeam_link.setExpression("Placement.Base.x", "Parameters.BuildingLength * Parameters.Bay5Ratio - Parameters.PostSize / 2")
    cbeam_link.setExpression("Placement.Base.y", "Parameters.PostSize")
    cbeam_link.setExpression("Placement.Base.z", "Parameters.WallHeight - Parameters.CeilingBeamHeight")

    # ------------------------------------------------------------------
    # 6. Ridge (double-beveled to RoofPitch) and Secondary Purlin (single-beveled)
    # ------------------------------------------------------------------
    ridge_body = _make_body(doc, "Ridge", COL_RIDGE)
    ridge_sk = ridge_body.newObject("Sketcher::SketchObject", "RidgeProfileSketch")
    ridge_sk.AttachmentSupport = [(ridge_body.Origin.OriginFeatures[5], "")]  # YZ_Plane (local X=Y, local Y=Z)
    ridge_sk.MapMode = "FlatFace"
    rs = 139.7
    drop = rs / 2.0 * (1.0 / 3.0)
    r_pts = [
        App.Vector(0, 0, 0),
        App.Vector(rs, 0, 0),
        App.Vector(rs, rs - drop, 0),
        App.Vector(rs / 2, rs, 0),
        App.Vector(0, rs - drop, 0),
    ]
    r_segs = [ridge_sk.addGeometry(Part.LineSegment(r_pts[i], r_pts[(i + 1) % 5]), False) for i in range(5)]
    for i in range(5):
        ridge_sk.addConstraint(Sketcher.Constraint("Coincident", r_segs[i], 2, r_segs[(i + 1) % 5], 1))
    ridge_sk.addConstraint(Sketcher.Constraint("Coincident", r_segs[0], 1, -1, 1))
    ridge_sk.addConstraint(Sketcher.Constraint("Horizontal", r_segs[0]))
    ridge_sk.addConstraint(Sketcher.Constraint("Vertical", r_segs[1]))
    ridge_sk.addConstraint(Sketcher.Constraint("Vertical", r_segs[4]))
    rc_w = ridge_sk.addConstraint(Sketcher.Constraint("DistanceX", r_segs[0], 1, r_segs[0], 2, rs))
    rc_h = ridge_sk.addConstraint(Sketcher.Constraint("DistanceY", r_segs[0], 1, r_segs[2], 2, rs))
    rc_px = ridge_sk.addConstraint(Sketcher.Constraint("DistanceX", r_segs[0], 1, r_segs[2], 2, rs / 2))
    rc_e1 = ridge_sk.addConstraint(Sketcher.Constraint("DistanceY", r_segs[1], 1, r_segs[1], 2, rs - drop))
    rc_e2 = ridge_sk.addConstraint(Sketcher.Constraint("DistanceY", r_segs[4], 2, r_segs[4], 1, rs - drop))
    ridge_sk.setExpression(f"Constraints[{rc_w}]", "Parameters.RidgeSize")
    ridge_sk.setExpression(f"Constraints[{rc_h}]", "Parameters.RidgeSize")
    ridge_sk.setExpression(f"Constraints[{rc_px}]", "Parameters.RidgeSize / 2")
    ridge_sk.setExpression(f"Constraints[{rc_e1}]", "Parameters.RidgeSize * (1 - Parameters.RoofPitch / 2)")
    ridge_sk.setExpression(f"Constraints[{rc_e2}]", "Parameters.RidgeSize * (1 - Parameters.RoofPitch / 2)")

    ridge_pad = ridge_body.newObject("PartDesign::Pad", "RidgePad")
    ridge_pad.Profile = ridge_sk
    ridge_pad.Length = 6705.6
    ridge_pad.setExpression("Length", "Parameters.BuildingLength")
    ridge_body.setExpression("Placement.Base.y", "Parameters.BuildingWidth / 2 - Parameters.RidgeSize / 2")
    ridge_body.setExpression("Placement.Base.z", "Parameters.WallHeight + Parameters.BuildingWidth / 2 * Parameters.RoofPitch - Parameters.RidgeSize")

    # Secondary Purlin (single-beveled outer edge)
    purlin_body = _make_body(doc, "SecondaryPurlin", COL_RIDGE)
    purlin_sk = purlin_body.newObject("Sketcher::SketchObject", "PurlinProfileSketch")
    purlin_sk.AttachmentSupport = [(purlin_body.Origin.OriginFeatures[5], "")]  # YZ_Plane
    purlin_sk.MapMode = "FlatFace"
    p_pts = [
        App.Vector(0, 0, 0),
        App.Vector(rs, 0, 0),
        App.Vector(rs, rs, 0),
        App.Vector(rs / 2, rs, 0),
        App.Vector(0, rs - drop, 0),
    ]
    p_segs = [purlin_sk.addGeometry(Part.LineSegment(p_pts[i], p_pts[(i + 1) % 5]), False) for i in range(5)]
    for i in range(5):
        purlin_sk.addConstraint(Sketcher.Constraint("Coincident", p_segs[i], 2, p_segs[(i + 1) % 5], 1))
    purlin_sk.addConstraint(Sketcher.Constraint("Coincident", p_segs[0], 1, -1, 1))
    purlin_sk.addConstraint(Sketcher.Constraint("Horizontal", p_segs[0]))
    purlin_sk.addConstraint(Sketcher.Constraint("Horizontal", p_segs[2]))
    purlin_sk.addConstraint(Sketcher.Constraint("Vertical", p_segs[1]))
    purlin_sk.addConstraint(Sketcher.Constraint("Vertical", p_segs[4]))
    prc_w = purlin_sk.addConstraint(Sketcher.Constraint("DistanceX", p_segs[0], 1, p_segs[0], 2, rs))
    prc_h = purlin_sk.addConstraint(Sketcher.Constraint("DistanceY", p_segs[1], 1, p_segs[1], 2, rs))
    prc_t = purlin_sk.addConstraint(Sketcher.Constraint("DistanceX", p_segs[2], 2, p_segs[2], 1, rs / 2))
    prc_e = purlin_sk.addConstraint(Sketcher.Constraint("DistanceY", p_segs[4], 2, p_segs[4], 1, rs - drop))
    purlin_sk.setExpression(f"Constraints[{prc_w}]", "Parameters.RidgeSize")
    purlin_sk.setExpression(f"Constraints[{prc_h}]", "Parameters.RidgeSize")
    purlin_sk.setExpression(f"Constraints[{prc_t}]", "Parameters.RidgeSize / 2")
    purlin_sk.setExpression(f"Constraints[{prc_e}]", "Parameters.RidgeSize * (1 - Parameters.RoofPitch / 2)")

    purlin_pad = purlin_body.newObject("PartDesign::Pad", "PurlinPad")
    purlin_pad.Profile = purlin_sk
    purlin_pad.Length = 6705.6
    purlin_pad.setExpression("Length", "Parameters.BuildingLength")
    purlin_body.setExpression("Placement.Base.y", "Parameters.PurlinYOffset - Parameters.RidgeSize / 2")
    purlin_body.setExpression(
        "Placement.Base.z",
        "Parameters.WallHeight + (Parameters.PurlinYOffset - Parameters.RidgeSize / 2) * Parameters.RoofPitch - Parameters.RidgeSize * (1 - Parameters.RoofPitch / 2)",
    )

    # ------------------------------------------------------------------
    # 7. Queen Posts: 3x Ridge Queen Posts + 3x Purlin Queen Posts
    # ------------------------------------------------------------------
    qp_ridge = _make_body(doc, "QueenPost_Ridge_1", COL_QUEEN)
    qpr_sk = qp_ridge.newObject("Sketcher::SketchObject", "QPRidgeSketch")
    qpr_sk.AttachmentSupport = [(qp_ridge.Origin.OriginFeatures[3], "")]
    qpr_sk.MapMode = "FlatFace"
    qrg0, qrg1, qrg2, qrg3 = _add_rect(qpr_sk, 0, 0, 101.6, 101.6)
    qpr_sk.addConstraint(Sketcher.Constraint("Coincident", qrg0, 1, -1, 1))
    qrc_w = qpr_sk.addConstraint(Sketcher.Constraint("DistanceX", qrg0, 1, qrg0, 2, 101.6))
    qrc_d = qpr_sk.addConstraint(Sketcher.Constraint("DistanceY", qrg1, 1, qrg1, 2, 101.6))
    qpr_sk.setExpression(f"Constraints[{qrc_w}]", "Parameters.QueenPostSize")
    qpr_sk.setExpression(f"Constraints[{qrc_d}]", "Parameters.QueenPostSize")

    qpr_pad = qp_ridge.newObject("PartDesign::Pad", "QPRidgePad")
    qpr_pad.Profile = qpr_sk
    qpr_pad.Length = 571.5
    qpr_pad.setExpression("Length", "Ridge.Placement.Base.z - Parameters.WallHeight")

    qp_ratios = ["Bay2Ratio", "Bay3Ratio", "Bay4Ratio"]
    for i, ratio in enumerate(qp_ratios):
        obj = qp_ridge if i == 0 else _make_link(doc, f"QueenPost_Ridge_{i+1}", qp_ridge, COL_QUEEN)
        obj.setExpression("Placement.Base.x", f"Parameters.BuildingLength * Parameters.{ratio} - Parameters.QueenPostSize / 2")
        obj.setExpression("Placement.Base.y", "Parameters.BuildingWidth / 2 - Parameters.QueenPostSize / 2")
        obj.setExpression("Placement.Base.z", "Parameters.WallHeight")

    qp_purlin = _make_body(doc, "QueenPost_Purlin_1", COL_QUEEN)
    qpp_sk = qp_purlin.newObject("Sketcher::SketchObject", "QPPurlinSketch")
    qpp_sk.AttachmentSupport = [(qp_purlin.Origin.OriginFeatures[3], "")]
    qpp_sk.MapMode = "FlatFace"
    qpg0, qpg1, qpg2, qpg3 = _add_rect(qpp_sk, 0, 0, 101.6, 101.6)
    qpp_sk.addConstraint(Sketcher.Constraint("Coincident", qpg0, 1, -1, 1))
    qpc_w = qpp_sk.addConstraint(Sketcher.Constraint("DistanceX", qpg0, 1, qpg0, 2, 101.6))
    qpc_d = qpp_sk.addConstraint(Sketcher.Constraint("DistanceY", qpg1, 1, qpg1, 2, 101.6))
    qpp_sk.setExpression(f"Constraints[{qpc_w}]", "Parameters.QueenPostSize")
    qpp_sk.setExpression(f"Constraints[{qpc_d}]", "Parameters.QueenPostSize")

    qpp_pad = qp_purlin.newObject("PartDesign::Pad", "QPPurlinPad")
    qpp_pad.Profile = qpp_sk
    qpp_pad.Length = 217.7
    qpp_pad.setExpression("Length", "SecondaryPurlin.Placement.Base.z - Parameters.WallHeight")

    for i, ratio in enumerate(qp_ratios):
        obj = qp_purlin if i == 0 else _make_link(doc, f"QueenPost_Purlin_{i+1}", qp_purlin, COL_QUEEN)
        obj.setExpression("Placement.Base.x", f"Parameters.BuildingLength * Parameters.{ratio} - Parameters.QueenPostSize / 2")
        obj.setExpression("Placement.Base.y", "Parameters.PurlinYOffset - Parameters.QueenPostSize / 2")
        obj.setExpression("Placement.Base.z", "Parameters.WallHeight")

    # ------------------------------------------------------------------
    # 8. Garage Door Header + Garage Door
    # ------------------------------------------------------------------
    hdr_body = _make_body(doc, "GarageDoorHeader", COL_HEADER)
    hdr_sk = hdr_body.newObject("Sketcher::SketchObject", "HeaderSketch")
    hdr_sk.AttachmentSupport = [(hdr_body.Origin.OriginFeatures[3], "")]
    hdr_sk.MapMode = "FlatFace"
    hg0, hg1, hg2, hg3 = _add_rect(hdr_sk, 0, 0, 88.9, 3352.8)
    hdr_sk.addConstraint(Sketcher.Constraint("Coincident", hg0, 1, -1, 1))
    hc_w = hdr_sk.addConstraint(Sketcher.Constraint("DistanceX", hg0, 1, hg0, 2, 88.9))
    hc_l = hdr_sk.addConstraint(Sketcher.Constraint("DistanceY", hg1, 1, hg1, 2, 3352.8))
    hdr_sk.setExpression(f"Constraints[{hc_w}]", "Parameters.DoorHeaderWidth")
    hdr_sk.setExpression(f"Constraints[{hc_l}]", "Parameters.DoorWidth")

    hdr_pad = hdr_body.newObject("PartDesign::Pad", "HeaderPad")
    hdr_pad.Profile = hdr_sk
    hdr_pad.Length = 177.8
    hdr_pad.setExpression("Length", "Parameters.DoorHeaderHeight")
    hdr_body.setExpression("Placement.Base.x", "Parameters.BuildingLength - Parameters.DoorHeaderWidth")
    hdr_body.setExpression("Placement.Base.y", "Parameters.DoorYOffset")
    hdr_body.setExpression("Placement.Base.z", "Parameters.DoorHeight")

    door_body = _make_body(doc, "GarageDoor", COL_DOOR)
    door_sk = door_body.newObject("Sketcher::SketchObject", "DoorSketch")
    door_sk.AttachmentSupport = [(door_body.Origin.OriginFeatures[3], "")]
    door_sk.MapMode = "FlatFace"
    dg0, dg1, dg2, dg3 = _add_rect(door_sk, 0, 0, 76.2, 3352.8)
    door_sk.addConstraint(Sketcher.Constraint("Coincident", dg0, 1, -1, 1))
    dc_w = door_sk.addConstraint(Sketcher.Constraint("DistanceX", dg0, 1, dg0, 2, 76.2))
    dc_l = door_sk.addConstraint(Sketcher.Constraint("DistanceY", dg1, 1, dg1, 2, 3352.8))
    door_sk.setExpression(f"Constraints[{dc_w}]", "Parameters.DoorThickness")
    door_sk.setExpression(f"Constraints[{dc_l}]", "Parameters.DoorWidth")

    door_pad = door_body.newObject("PartDesign::Pad", "DoorPad")
    door_pad.Profile = door_sk
    door_pad.Length = 2133.6
    door_pad.setExpression("Length", "Parameters.DoorHeight")
    door_body.setExpression("Placement.Base.x", "Parameters.BuildingLength - Parameters.DoorThickness")
    door_body.setExpression("Placement.Base.y", "Parameters.DoorYOffset")

    # ------------------------------------------------------------------
    # 9. Recompute, verify solids, verify parametricity, save
    # ------------------------------------------------------------------
    doc.recompute()

    # Check for errors & invalid solids
    errors = []
    for obj in doc.Objects:
        if hasattr(obj, "State") and "Invalid" in obj.State:
            errors.append(f"{obj.Name}: invalid state {obj.State}")
        if hasattr(obj, "Shape") and obj.TypeId in ("PartDesign::Body", "App::Link"):
            if obj.Shape.isNull() or not obj.Shape.isValid():
                errors.append(f"{obj.Name}: invalid shape")
    if errors:
        raise RuntimeError("Model validation failed:\n" + "\n".join(errors))

    if "--no-verify" not in sys.argv:
        # Parametricity check: increase BuildingLength (+1000 mm) and RoofPitch (4:12 -> 6:12)
        orig_len = float(params.BuildingLength)
        orig_pitch = float(params.RoofPitch)
        orig_ridge_z = float(ridge_body.Placement.Base.z)
        orig_qp_len = float(qpr_pad.Length)

        params.BuildingLength = orig_len + 1000.0
        params.RoofPitch = 0.5  # 6:12
        doc.recompute()

        new_ridge_len = float(ridge_pad.Length)
        new_ridge_z = float(ridge_body.Placement.Base.z)
        new_qp_len = float(qpr_pad.Length)
        assert abs(new_ridge_len - (orig_len + 1000.0)) < 1e-3, f"Ridge length did not update: {new_ridge_len}"
        assert new_ridge_z > orig_ridge_z + 300.0, f"Ridge Z did not rise with pitch: {orig_ridge_z} -> {new_ridge_z}"
        assert new_qp_len > orig_qp_len + 300.0, f"QueenPost height did not grow: {orig_qp_len} -> {new_qp_len}"
        for obj in doc.Objects:
            if hasattr(obj, "Shape") and obj.TypeId in ("PartDesign::Body", "App::Link"):
                assert obj.Shape.isValid(), f"Invalid shape after parametric tweak: {obj.Name}"

        # Restore nominal dimensions
        params.BuildingLength = orig_len
        params.RoofPitch = orig_pitch
        doc.recompute()
        print(
            f"Parametricity check OK: RidgePad.Length {orig_len:.1f} -> {new_ridge_len:.1f}, "
            f"Ridge.z {orig_ridge_z:.1f} -> {new_ridge_z:.1f}, QPRidgePad.Length {orig_qp_len:.1f} -> {new_qp_len:.1f}"
        )

    doc.saveAs(str(OUT_FCSTD))
    print(f"Saved {OUT_FCSTD} ({len(doc.Objects)} objects)")

    if App.GuiUp:
        import FreeCADGui
        from PySide6 import QtWidgets

        # Hide master reference sketches for a clean timber-frame render
        master_plan.ViewObject.Visibility = False
        master_roof.ViewObject.Visibility = False
        view = FreeCADGui.activeDocument().activeView()
        view.setCameraType("Orthographic")
        view.viewIsometric()
        view.fitAll()
        QtWidgets.QApplication.processEvents()

    return doc


if __name__ in ("__main__", "build"):
    build_model()

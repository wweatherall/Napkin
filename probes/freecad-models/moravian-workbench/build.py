#!/usr/bin/env python3
"""Build a parametric FreeCAD 1.1.4 reference model of William's Moravian Workbench.

Design & FreeCAD idioms used:
  - App::VarSet (Parameters) for all driving woodworking dimensions (mm, exact imperial)
  - Master Sketcher skeletons (MasterSideSkeleton on XZ_Plane, MasterEndSkeleton on YZ_Plane)
  - PartDesign::Body for every unique timber/hardware part with expression-driven features
  - FreeCAD 1.1 Assembly::AssemblyObject + Assembly::JointGroup (GroundedJoint / Fixed)
    for the LegAssembly_Left and LegVise sub-assemblies, plus App::Link for the
    mirrored/rotated LegAssembly_Right and 4x TuskWedge instances
  - Top-level App::Part (MoravianWorkbench) organizing the whole bench

Run via:
  python3 tools/freecad_probe.py probes/freecad-models/moravian-workbench/build.py
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

import FreeCAD as App
import Part
import Sketcher

# FreeCAD 1.1 Assembly workbench (JointObject lives in Mod/Assembly)
import Assembly
_ASM_MOD = Path(App.getResourceDir()) / "Mod" / "Assembly"
if str(_ASM_MOD) not in sys.path:
    sys.path.insert(0, str(_ASM_MOD))
import JointObject


OUT_DIR = Path(__file__).resolve().parent
FCSTD_PATH = OUT_DIR / "moravian-workbench.FCStd"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def add_var(vs, group: str, name: str, prop_type: str, value, doc_str: str = "") -> None:
    if not hasattr(vs, name):
        vs.addProperty(prop_type, name, group, doc_str)
    setattr(vs, name, value)


def make_rect_sketch(body, name: str, plane_name: str, x0_expr: str, y0_expr: str,
                     w_expr: str, h_expr: str, doc) -> object:
    """Create a fully constrained axis-aligned rectangle sketch on a body plane."""
    sk = body.newObject("Sketcher::SketchObject", name)
    sk.AttachmentSupport = [(doc.getObject(body.Origin.OriginFeatures[0].Name), "")]
    # Map plane name to body's Origin plane
    plane_map = {"XY_Plane": 3, "XZ_Plane": 4, "YZ_Plane": 5}
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[plane_map[plane_name]], "")]
    sk.MapMode = "FlatFace"

    # Initial placeholder coordinates (overridden by constraints)
    g0 = sk.addGeometry(Part.LineSegment(App.Vector(0, 0, 0), App.Vector(100, 0, 0)), False)
    g1 = sk.addGeometry(Part.LineSegment(App.Vector(100, 0, 0), App.Vector(100, 100, 0)), False)
    g2 = sk.addGeometry(Part.LineSegment(App.Vector(100, 100, 0), App.Vector(0, 100, 0)), False)
    g3 = sk.addGeometry(Part.LineSegment(App.Vector(0, 100, 0), App.Vector(0, 0, 0)), False)

    sk.addConstraint(Sketcher.Constraint("Coincident", g0, 2, g1, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", g1, 2, g2, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", g2, 2, g3, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", g3, 2, g0, 1))
    sk.addConstraint(Sketcher.Constraint("Horizontal", g0))
    sk.addConstraint(Sketcher.Constraint("Horizontal", g2))
    sk.addConstraint(Sketcher.Constraint("Vertical", g1))
    sk.addConstraint(Sketcher.Constraint("Vertical", g3))

    c_x = sk.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, g0, 1, 0.0))
    c_y = sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, g0, 1, 0.0))
    c_w = sk.addConstraint(Sketcher.Constraint("DistanceX", g0, 1, g0, 2, 100.0))
    c_h = sk.addConstraint(Sketcher.Constraint("DistanceY", g1, 1, g1, 2, 100.0))

    sk.setExpression(f"Constraints[{c_x}]", x0_expr)
    sk.setExpression(f"Constraints[{c_y}]", y0_expr)
    sk.setExpression(f"Constraints[{c_w}]", w_expr)
    sk.setExpression(f"Constraints[{c_h}]", h_expr)
    return sk


def add_pad(body, name: str, sketch, length_expr: str, reversed_pad: bool = False,
            symmetric: bool = False) -> object:
    pad = body.newObject("PartDesign::Pad", name)
    pad.Profile = sketch
    pad.Type = "Length"
    pad.Reversed = reversed_pad
    if symmetric:
        pad.SideType = "Symmetric"
    pad.setExpression("Length", length_expr)
    return pad


def add_pocket(body, name: str, sketch, length_expr: str = "100 mm",
               through_all: bool = False, symmetric: bool = False,
               reversed_cut: bool = False) -> object:
    pkt = body.newObject("PartDesign::Pocket", name)
    pkt.Profile = sketch
    pkt.Type = "ThroughAll" if through_all else "Length"
    if symmetric:
        pkt.SideType = "Symmetric"
    pkt.Reversed = reversed_cut
    if not through_all:
        pkt.setExpression("Length", length_expr)
    return pkt


def make_polygon_sketch(body, name: str, plane_name: str, pts_2d: list[tuple[float, float]]) -> object:
    """Create a closed polygon sketch on a body plane from explicit (u, v) points."""
    sk = body.newObject("Sketcher::SketchObject", name)
    plane_map = {"XY_Plane": 3, "XZ_Plane": 4, "YZ_Plane": 5}
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[plane_map[plane_name]], "")]
    sk.MapMode = "FlatFace"

    n = len(pts_2d)
    geoms = []
    for i in range(n):
        x1, y1 = pts_2d[i]
        x2, y2 = pts_2d[(i + 1) % n]
        g = sk.addGeometry(Part.LineSegment(App.Vector(x1, y1, 0), App.Vector(x2, y2, 0)), False)
        geoms.append(g)
    for i in range(n):
        sk.addConstraint(Sketcher.Constraint("Coincident", geoms[i], 2, geoms[(i + 1) % n], 1))
    return sk


def set_color(obj, rgb: tuple[float, float, float]) -> None:
    if App.GuiUp and hasattr(obj, "ViewObject") and obj.ViewObject is not None:
        if hasattr(obj.ViewObject, "ShapeColor"):
            obj.ViewObject.ShapeColor = rgb


# ---------------------------------------------------------------------------
# Main builder
# ---------------------------------------------------------------------------

def build_model() -> App.Document:
    if App.ActiveDocument and App.ActiveDocument.Name == "MoravianWorkbench":
        App.closeDocument("MoravianWorkbench")
    doc = App.newDocument("MoravianWorkbench")

    # 1. Driving Parameters (App::VarSet)
    vs = doc.addObject("App::VarSet", "Parameters")

    # Overall bench dimensions (exact imperial converted to mm)
    add_var(vs, "Bench", "BenchLength", "App::PropertyLength", 2235.2, "88 in")
    add_var(vs, "Bench", "TopWidth", "App::PropertyLength", 355.6, "14 in")
    add_var(vs, "Bench", "TrayWidth", "App::PropertyLength", 254.0, "10 in")
    add_var(vs, "Bench", "TopThickness", "App::PropertyLength", 88.9, "3.5 in")
    add_var(vs, "Bench", "BenchHeight", "App::PropertyLength", 914.4, "36 in")

    # Derived overall dimensions
    add_var(vs, "Bench", "BenchDepth", "App::PropertyLength", 609.6, "TopWidth + TrayWidth")
    vs.setExpression("BenchDepth", "TopWidth + TrayWidth")
    add_var(vs, "Bench", "LegHeight", "App::PropertyLength", 825.5, "BenchHeight - TopThickness")
    vs.setExpression("LegHeight", "BenchHeight - TopThickness")

    # Trestle & Leg splay parameters
    add_var(vs, "Trestle", "LegSplayAngle", "App::PropertyAngle", 15.0, "15 deg splay")
    add_var(vs, "Trestle", "LegThickness", "App::PropertyLength", 79.375, "3.125 in (along Y)")
    add_var(vs, "Trestle", "LegStockWidth", "App::PropertyLength", 101.6, "4.0 in (perp to leg)")
    add_var(vs, "Trestle", "LeftOverhang", "App::PropertyLength", 79.2, "3.125 in left top overhang")
    add_var(vs, "Trestle", "RightOverhang", "App::PropertyLength", 430.8, "17 in right tail overhang")

    add_var(vs, "Trestle", "TrestleSpanBottom", "App::PropertyLength", 1725.2, "Outer-to-outer at floor")
    vs.setExpression("TrestleSpanBottom", "BenchLength - LeftOverhang - RightOverhang")

    add_var(vs, "Trestle", "LegFootX", "App::PropertyLength", 105.184, "LegStockWidth / cos(LegSplayAngle)")
    vs.setExpression("LegFootX", "LegStockWidth / cos(LegSplayAngle)")

    add_var(vs, "Trestle", "LegSplayRun", "App::PropertyLength", 221.192, "LegHeight * tan(LegSplayAngle)")
    vs.setExpression("LegSplayRun", "LegHeight * tan(LegSplayAngle)")

    # Stretchers
    add_var(vs, "Stretchers", "BottomStretcherZ", "App::PropertyLength", 34.3, "Bottom of short bottom stretcher")
    add_var(vs, "Stretchers", "BottomStretcherH", "App::PropertyLength", 69.4, "Height of short bottom stretcher")
    add_var(vs, "Stretchers", "MidStretcherZ", "App::PropertyLength", 467.2, "Bottom of mid short stretcher")
    add_var(vs, "Stretchers", "MidStretcherH", "App::PropertyLength", 85.8, "Height of mid short stretcher")
    add_var(vs, "Stretchers", "TopStretcherH", "App::PropertyLength", 90.0, "Height of short top stretcher")

    add_var(vs, "Stretchers", "LongStretcherZ", "App::PropertyLength", 190.7, "Bottom of long stretchers")
    add_var(vs, "Stretchers", "LongStretcherH", "App::PropertyLength", 101.6, "4.0 in")
    add_var(vs, "Stretchers", "FrontStretcherThick", "App::PropertyLength", 69.85, "2.75 in")
    add_var(vs, "Stretchers", "BackStretcherThick", "App::PropertyLength", 63.5, "2.50 in")
    add_var(vs, "Stretchers", "TenonThick", "App::PropertyLength", 28.575, "1.125 in")
    add_var(vs, "Stretchers", "TenonOverhang", "App::PropertyLength", 180.975, "7.125 in past inner leg face")

    # Shoulder-to-shoulder span at Z = LongStretcherZ (inner leg face to inner leg face)
    add_var(vs, "Stretchers", "LongShoulderSpan", "App::PropertyLength", 1412.6, "")
    vs.setExpression(
        "LongShoulderSpan",
        "TrestleSpanBottom - 2 * LegFootX - 2 * LongStretcherZ * tan(LegSplayAngle)",
    )

    # Tusk wedge
    add_var(vs, "Wedge", "WedgeLength", "App::PropertyLength", 222.25, "8.75 in")
    add_var(vs, "Wedge", "WedgeThick", "App::PropertyLength", 9.525, "0.375 in")
    add_var(vs, "Wedge", "WedgeTopW", "App::PropertyLength", 50.8, "2.0 in")
    add_var(vs, "Wedge", "WedgeTipW", "App::PropertyLength", 25.65, "1.01 in")

    # Leg Vise & Backer
    add_var(vs, "Vise", "ViseX", "App::PropertyLength", 335.6, "Left edge of leg vise chop")
    add_var(vs, "Vise", "ViseChopW", "App::PropertyLength", 203.2, "8.0 in")
    add_var(vs, "Vise", "ViseChopThick", "App::PropertyLength", 63.5, "2.5 in")
    add_var(vs, "Vise", "ViseChopH", "App::PropertyLength", 730.0, "28.74 in")
    add_var(vs, "Vise", "ViseScrewZ", "App::PropertyLength", 690.0, "Center Z of vise screw")
    add_var(vs, "Vise", "ViseScrewDia", "App::PropertyLength", 38.1, "1.5 in")
    add_var(vs, "Vise", "ViseHandleLen", "App::PropertyLength", 387.35, "15.25 in")

    doc.recompute()

    # 2. Master Skeleton Sketches (XZ side elevation & YZ end elevation)
    sk_side = doc.addObject("Sketcher::SketchObject", "MasterSideSkeleton")
    sk_side.Placement = App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(1, 0, 0), 90))
    # Benchtop rectangle in XZ (X in [0..BenchLength], Z in [LegHeight..BenchHeight])
    l_top_b = sk_side.addGeometry(Part.LineSegment(App.Vector(0, 825.5, 0), App.Vector(2235.2, 825.5, 0)), False)
    l_top_r = sk_side.addGeometry(Part.LineSegment(App.Vector(2235.2, 825.5, 0), App.Vector(2235.2, 914.4, 0)), False)
    l_top_t = sk_side.addGeometry(Part.LineSegment(App.Vector(2235.2, 914.4, 0), App.Vector(0, 914.4, 0)), False)
    l_top_l = sk_side.addGeometry(Part.LineSegment(App.Vector(0, 914.4, 0), App.Vector(0, 825.5, 0)), False)
    sk_side.addConstraint(Sketcher.Constraint("Coincident", l_top_b, 2, l_top_r, 1))
    sk_side.addConstraint(Sketcher.Constraint("Coincident", l_top_r, 2, l_top_t, 1))
    sk_side.addConstraint(Sketcher.Constraint("Coincident", l_top_t, 2, l_top_l, 1))
    sk_side.addConstraint(Sketcher.Constraint("Coincident", l_top_l, 2, l_top_b, 1))
    sk_side.addConstraint(Sketcher.Constraint("Horizontal", l_top_b))
    sk_side.addConstraint(Sketcher.Constraint("Horizontal", l_top_t))
    sk_side.addConstraint(Sketcher.Constraint("Vertical", l_top_r))
    sk_side.addConstraint(Sketcher.Constraint("Vertical", l_top_l))
    sk_side.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, l_top_b, 1, 0.0))
    c_bh = sk_side.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, l_top_b, 1, 825.5))
    c_bl = sk_side.addConstraint(Sketcher.Constraint("DistanceX", l_top_b, 1, l_top_b, 2, 2235.2))
    c_tt = sk_side.addConstraint(Sketcher.Constraint("DistanceY", l_top_r, 1, l_top_r, 2, 88.9))
    sk_side.setExpression(f"Constraints[{c_bh}]", "Parameters.LegHeight")
    sk_side.setExpression(f"Constraints[{c_bl}]", "Parameters.BenchLength")
    sk_side.setExpression(f"Constraints[{c_tt}]", "Parameters.TopThickness")

    # Left & right leg outer splay lines in MasterSideSkeleton
    l_leg_l = sk_side.addGeometry(Part.LineSegment(App.Vector(79.2, 0, 0), App.Vector(300.4, 825.5, 0)), True)
    l_leg_r = sk_side.addGeometry(Part.LineSegment(App.Vector(1804.4, 0, 0), App.Vector(1583.2, 825.5, 0)), True)
    sk_side.addConstraint(Sketcher.Constraint("PointOnObject", l_leg_l, 1, -1))
    sk_side.addConstraint(Sketcher.Constraint("PointOnObject", l_leg_r, 1, -1))
    sk_side.addConstraint(Sketcher.Constraint("PointOnObject", l_leg_l, 2, l_top_b))
    sk_side.addConstraint(Sketcher.Constraint("PointOnObject", l_leg_r, 2, l_top_b))
    c_lo = sk_side.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, l_leg_l, 1, 79.2))
    c_ts = sk_side.addConstraint(Sketcher.Constraint("DistanceX", l_leg_l, 1, l_leg_r, 1, 1725.2))
    c_ang_l = sk_side.addConstraint(Sketcher.Constraint("Angle", -2, 1, l_leg_l, 1, math.radians(-15.0)))
    c_ang_r = sk_side.addConstraint(Sketcher.Constraint("Angle", -2, 1, l_leg_r, 1, math.radians(15.0)))
    sk_side.setExpression(f"Constraints[{c_lo}]", "Parameters.LeftOverhang")
    sk_side.setExpression(f"Constraints[{c_ts}]", "Parameters.TrestleSpanBottom")
    sk_side.setExpression(f"Constraints[{c_ang_l}]", "-Parameters.LegSplayAngle")
    sk_side.setExpression(f"Constraints[{c_ang_r}]", "Parameters.LegSplayAngle")

    sk_end = doc.addObject("Sketcher::SketchObject", "MasterEndSkeleton")
    sk_end.Placement = App.Placement(
        App.Vector(0, 0, 0),
        App.Rotation(App.Vector(1, 1, 1), 120),  # YZ plane
    )
    # Front slab + Tool tray profile in YZ
    e_front = sk_end.addGeometry(Part.LineSegment(App.Vector(0, 825.5, 0), App.Vector(355.6, 825.5, 0)), False)
    e_tray = sk_end.addGeometry(Part.LineSegment(App.Vector(355.6, 825.5, 0), App.Vector(609.6, 825.5, 0)), False)
    sk_end.addConstraint(Sketcher.Constraint("Coincident", e_front, 2, e_tray, 1))
    sk_end.addConstraint(Sketcher.Constraint("Horizontal", e_front))
    sk_end.addConstraint(Sketcher.Constraint("Horizontal", e_tray))
    sk_end.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, e_front, 1, 0.0))
    c_ez = sk_end.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, e_front, 1, 825.5))
    c_ew = sk_end.addConstraint(Sketcher.Constraint("DistanceX", e_front, 1, e_front, 2, 355.6))
    c_et = sk_end.addConstraint(Sketcher.Constraint("DistanceX", e_tray, 1, e_tray, 2, 254.0))
    sk_end.setExpression(f"Constraints[{c_ez}]", "Parameters.LegHeight")
    sk_end.setExpression(f"Constraints[{c_ew}]", "Parameters.TopWidth")
    sk_end.setExpression(f"Constraints[{c_et}]", "Parameters.TrayWidth")

    # 3. Top & ToolTray (PartDesign::Body)
    parts_grp = doc.addObject("App::DocumentObjectGroup", "Parts")

    top_body = doc.addObject("PartDesign::Body", "Top_Body")
    top_sk = make_rect_sketch(
        top_body, "TopProfile", "XY_Plane",
        "0 mm", "0 mm", "Parameters.BenchLength", "Parameters.TopWidth", doc
    )
    top_pad = add_pad(top_body, "TopPad", top_sk, "Parameters.TopThickness")
    top_body.Placement = App.Placement(App.Vector(0, 0, vs.LegHeight.Value), App.Rotation())
    top_body.setExpression("Placement.Base.z", "Parameters.LegHeight")
    set_color(top_body, (0.76, 0.60, 0.42))

    tray_body = doc.addObject("PartDesign::Body", "ToolTray_Body")
    tray_sk = make_rect_sketch(
        tray_body, "TrayProfile", "XY_Plane",
        "0 mm", "0 mm", "Parameters.BenchLength", "Parameters.TrayWidth", doc
    )
    add_pad(tray_body, "TrayPad", tray_sk, "Parameters.TopThickness")
    # Recessed pocket leaving 25.4 mm bottom and 25.4 mm walls on left, right, back
    tray_pkt_sk = make_rect_sketch(
        tray_body, "TrayPocketProfile", "XY_Plane",
        "25.4 mm", "-5 mm", "Parameters.BenchLength - 50.8 mm", "Parameters.TrayWidth - 20.4 mm", doc
    )
    tray_pkt_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, vs.TopThickness.Value), App.Rotation())
    tray_pkt_sk.setExpression("AttachmentOffset.Base.z", "Parameters.TopThickness")
    add_pocket(tray_body, "TrayRecess", tray_pkt_sk, "Parameters.TopThickness - 25.4 mm")
    tray_body.Placement = App.Placement(App.Vector(0, vs.TopWidth.Value, vs.LegHeight.Value), App.Rotation())
    tray_body.setExpression("Placement.Base.y", "Parameters.TopWidth")
    tray_body.setExpression("Placement.Base.z", "Parameters.LegHeight")
    set_color(tray_body, (0.72, 0.56, 0.38))

    # 4. Leg_Body (splayed 15 deg in XZ, padded along Y = LegThickness)
    leg_body = doc.addObject("PartDesign::Body", "Leg_Body")
    parts_grp.addObject(leg_body)
    # In XZ_Plane: sketch X = world X_local, sketch Y = world Z
    leg_sk = leg_body.newObject("Sketcher::SketchObject", "LegProfile")
    leg_sk.AttachmentSupport = [(leg_body.Origin.OriginFeatures[4], "")]  # XZ_Plane
    leg_sk.MapMode = "FlatFace"
    # Parallelogram: (0,0) -> (LegFootX, 0) -> (LegFootX + LegSplayRun, LegHeight) -> (LegSplayRun, LegHeight)
    lg0 = leg_sk.addGeometry(Part.LineSegment(App.Vector(0, 0, 0), App.Vector(105.18, 0, 0)), False)
    lg1 = leg_sk.addGeometry(Part.LineSegment(App.Vector(105.18, 0, 0), App.Vector(326.38, 825.5, 0)), False)
    lg2 = leg_sk.addGeometry(Part.LineSegment(App.Vector(326.38, 825.5, 0), App.Vector(221.19, 825.5, 0)), False)
    lg3 = leg_sk.addGeometry(Part.LineSegment(App.Vector(221.19, 825.5, 0), App.Vector(0, 0, 0)), False)
    leg_sk.addConstraint(Sketcher.Constraint("Coincident", lg0, 2, lg1, 1))
    leg_sk.addConstraint(Sketcher.Constraint("Coincident", lg1, 2, lg2, 1))
    leg_sk.addConstraint(Sketcher.Constraint("Coincident", lg2, 2, lg3, 1))
    leg_sk.addConstraint(Sketcher.Constraint("Coincident", lg3, 2, lg0, 1))
    leg_sk.addConstraint(Sketcher.Constraint("Coincident", lg0, 1, -1, 1))
    leg_sk.addConstraint(Sketcher.Constraint("Horizontal", lg0))
    leg_sk.addConstraint(Sketcher.Constraint("Horizontal", lg2))
    c_lfw = leg_sk.addConstraint(Sketcher.Constraint("DistanceX", lg0, 1, lg0, 2, 105.184))
    c_ltw = leg_sk.addConstraint(Sketcher.Constraint("DistanceX", lg2, 2, lg2, 1, 105.184))
    c_lh = leg_sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, lg2, 2, 825.5))
    c_lsr = leg_sk.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, lg2, 2, 221.192))
    leg_sk.setExpression(f"Constraints[{c_lfw}]", "Parameters.LegFootX")
    leg_sk.setExpression(f"Constraints[{c_ltw}]", "Parameters.LegFootX")
    leg_sk.setExpression(f"Constraints[{c_lh}]", "Parameters.LegHeight")
    leg_sk.setExpression(f"Constraints[{c_lsr}]", "Parameters.LegSplayRun")

    # Note: XZ_Plane normal in PartDesign points toward -Y, so Reversed=True pads in +Y!
    add_pad(leg_body, "LegPad", leg_sk, "Parameters.LegThickness", reversed_pad=True)

    # Through-mortise in Leg for Front/Back Long Stretcher tenon
    mort_sk = make_rect_sketch(
        leg_body, "LongTenonMortise", "XZ_Plane",
        "-20 mm", "Parameters.LongStretcherZ", "400 mm", "Parameters.LongStretcherH", doc
    )
    # Offset along Y into the middle of LegThickness (leaves 15.875 mm cheek on front, 28.575 mm mortise)
    mort_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, -15.875), App.Rotation())
    # Wait: XZ_Plane normal is -Y, so +Z of sketch is -Y; -15.875 along sketch normal = +15.875 in +Y
    add_pocket(leg_body, "LongTenonMortiseCut", mort_sk, "Parameters.TenonThick", reversed_cut=True)
    set_color(leg_body, (0.68, 0.50, 0.34))

    # 5. Short Stretchers (Top, Mid, Bottom) in LegAssembly local coordinates
    short_top_body = doc.addObject("PartDesign::Body", "ShortTopStretcher_Body")
    parts_grp.addObject(short_top_body)
    st_sk = make_rect_sketch(
        short_top_body, "ShortTopProfile", "XZ_Plane",
        "Parameters.LegSplayRun - 18 mm", "Parameters.LegHeight - Parameters.TopStretcherH",
        "73.2 mm", "Parameters.TopStretcherH", doc
    )
    add_pad(short_top_body, "ShortTopPad", st_sk, "Parameters.BenchDepth", reversed_pad=True)
    set_color(short_top_body, (0.65, 0.47, 0.31))

    mid_short_body = doc.addObject("PartDesign::Body", "MidShortStretcher_Body")
    parts_grp.addObject(mid_short_body)
    ms_sk = make_rect_sketch(
        mid_short_body, "MidShortProfile", "XZ_Plane",
        "Parameters.MidStretcherZ * tan(Parameters.LegSplayAngle) + 12 mm",
        "Parameters.MidStretcherZ",
        "60.0 mm", "Parameters.MidStretcherH", doc
    )
    add_pad(mid_short_body, "MidShortPad", ms_sk, "Parameters.BenchDepth", reversed_pad=True)
    set_color(mid_short_body, (0.65, 0.47, 0.31))

    bot_short_body = doc.addObject("PartDesign::Body", "ShortBottomStretcher_Body")
    parts_grp.addObject(bot_short_body)
    bs_sk = make_rect_sketch(
        bot_short_body, "ShortBottomProfile", "XZ_Plane",
        "Parameters.BottomStretcherZ * tan(Parameters.LegSplayAngle) + 25 mm",
        "Parameters.BottomStretcherZ",
        "41.4 mm", "Parameters.BottomStretcherH", doc
    )
    bs_pad = add_pad(bot_short_body, "ShortBottomPad", bs_sk, "Parameters.BenchDepth - 50.8 mm", reversed_pad=True)
    bot_short_body.Placement = App.Placement(App.Vector(0, 25.4, 0), App.Rotation())
    set_color(bot_short_body, (0.65, 0.47, 0.31))

    # 6. Long Stretchers (FrontStretcher_Body & BackStretcher_Body) with angled shoulders & tusk mortises
    def build_long_stretcher(name: str, thick_expr: str, y_pos_expr: str, is_front: bool) -> object:
        body = doc.addObject("PartDesign::Body", name)
        # Main beam between shoulders (actually slightly extended so through-tenons are integral)
        # Total length = LongShoulderSpan + 2 * TenonOverhang
        # Centered around X = LeftOverhang + TrestleSpanBottom / 2
        # Let's build in local coords with X=0 at left shoulder bottom, then place!
        main_sk = make_rect_sketch(
            body, f"{name}_BeamProfile", "XZ_Plane",
            "-Parameters.TenonOverhang", "0 mm",
            "Parameters.LongShoulderSpan + 2 * Parameters.TenonOverhang",
            "Parameters.LongStretcherH", doc
        )
        add_pad(body, f"{name}_TenonPad", main_sk, "Parameters.TenonThick", reversed_pad=True)

        # Thicker center body between the two angled leg shoulders
        # At Z=0, left shoulder is at X=0, right shoulder is at X=LongShoulderSpan.
        # At Z=LongStretcherH, left shoulder shifts +LongStretcherH*tan(15) and right shifts -LongStretcherH*tan(15).
        # To keep it simple and 100% parametric: pad the full shoulder-to-shoulder body, then pocket the 15-deg cheeks!
        center_sk = make_rect_sketch(
            body, f"{name}_BodyProfile", "XZ_Plane",
            "0 mm", "0 mm",
            "Parameters.LongShoulderSpan", "Parameters.LongStretcherH", doc
        )
        center_pad = add_pad(body, f"{name}_BodyPad", center_sk, thick_expr, reversed_pad=True)
        # Shift tenon pad into Y = [15.875 .. 15.875 + TenonThick]
        main_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, -15.875), App.Rotation())

        # Tusk wedge mortise holes through both tenons (left at X = -LegFootX - wedge_off, right at X = LongShoulderSpan + LegFootX + wedge_off)
        w_l_sk = make_rect_sketch(
            body, f"{name}_LeftWedgeMortise", "XZ_Plane",
            "-Parameters.LegFootX - 36 mm", "-10 mm",
            "26 mm", "Parameters.LongStretcherH + 20 mm", doc
        )
        w_l_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, -15.875 - 9.525), App.Rotation())
        add_pocket(body, f"{name}_LeftWedgeCut", w_l_sk, "Parameters.WedgeThick", reversed_cut=True)

        w_r_sk = make_rect_sketch(
            body, f"{name}_RightWedgeMortise", "XZ_Plane",
            "Parameters.LongShoulderSpan + Parameters.LegFootX + 10 mm", "-10 mm",
            "26 mm", "Parameters.LongStretcherH + 20 mm", doc
        )
        w_r_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, -15.875 - 9.525), App.Rotation())
        add_pocket(body, f"{name}_RightWedgeCut", w_r_sk, "Parameters.WedgeThick", reversed_cut=True)

        body.Placement = App.Placement(
            App.Vector(
                vs.LeftOverhang.Value + vs.LegFootX.Value + vs.LongStretcherZ.Value * math.tan(math.radians(15.0)),
                0.0,
                vs.LongStretcherZ.Value,
            ),
            App.Rotation(),
        )
        body.setExpression(
            "Placement.Base.x",
            "Parameters.LeftOverhang + Parameters.LegFootX + Parameters.LongStretcherZ * tan(Parameters.LegSplayAngle)",
        )
        body.setExpression("Placement.Base.y", y_pos_expr)
        body.setExpression("Placement.Base.z", "Parameters.LongStretcherZ")
        set_color(body, (0.70, 0.52, 0.35))
        return body

    front_stretcher = build_long_stretcher("FrontStretcher_Body", "Parameters.FrontStretcherThick", "0 mm", True)
    back_stretcher = build_long_stretcher(
        "BackStretcher_Body", "Parameters.BackStretcherThick",
        "Parameters.BenchDepth - Parameters.BackStretcherThick", False
    )

    # 7. TuskWedge_Body (1 template body + 4 App::Link instances)
    wedge_body = doc.addObject("PartDesign::Body", "TuskWedge_Body")
    parts_grp.addObject(wedge_body)
    w_pts = [
        (0.0, 0.0),
        (50.8, 0.0),
        (25.65, -222.25),
        (0.0, -222.25),
    ]
    w_sk = make_polygon_sketch(wedge_body, "TuskWedgeProfile", "XZ_Plane", w_pts)
    add_pad(wedge_body, "TuskWedgePad", w_sk, "Parameters.WedgeThick", reversed_pad=True)
    wedge_body.Visibility = False
    set_color(wedge_body, (0.52, 0.32, 0.18))

    # 8. Backer_Body (for Leg Vise)
    backer_body = doc.addObject("PartDesign::Body", "Backer_Body")
    bk_sk = make_rect_sketch(
        backer_body, "BackerProfile", "XZ_Plane",
        "0 mm", "0 mm", "222.25 mm", "577.2 mm", doc
    )
    add_pad(backer_body, "BackerPad", bk_sk, "Parameters.FrontStretcherThick", reversed_pad=True)
    backer_body.Placement = App.Placement(App.Vector(330.0, 0.0, 273.3), App.Rotation())
    set_color(backer_body, (0.68, 0.50, 0.34))

    # 9. Leg Vise parts (Chop, Screw, Handle)
    chop_body = doc.addObject("PartDesign::Body", "ViseChop_Body")
    parts_grp.addObject(chop_body)
    w_c = vs.ViseChopW.Value
    h_c = vs.ViseChopH.Value
    chop_pts = [
        (0.0, 0.0),
        (w_c, 0.0),
        (w_c, h_c - 60.0),
        (w_c - 22.0, h_c),
        (22.0, h_c),
        (0.0, h_c - 60.0),
    ]
    ch_sk = make_polygon_sketch(chop_body, "ChopProfile", "XZ_Plane", chop_pts)
    add_pad(chop_body, "ChopPad", ch_sk, "Parameters.ViseChopThick", reversed_pad=True)
    # Parallel guide bar extending +Y at bottom of chop
    guide_sk = make_rect_sketch(
        chop_body, "GuideBarProfile", "XZ_Plane",
        "Parameters.ViseChopW / 2 - 12.7 mm", "50 mm", "25.4 mm", "50.8 mm", doc
    )
    guide_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, -vs.ViseChopThick.Value), App.Rotation())
    add_pad(chop_body, "GuideBarPad", guide_sk, "457.2 mm", reversed_pad=True)
    set_color(chop_body, (0.74, 0.58, 0.40))

    screw_body = doc.addObject("PartDesign::Body", "ViseScrew_Body")
    parts_grp.addObject(screw_body)
    sc_sk = screw_body.newObject("Sketcher::SketchObject", "ScrewShaftProfile")
    sc_sk.AttachmentSupport = [(screw_body.Origin.OriginFeatures[4], "")]  # XZ_Plane
    sc_sk.MapMode = "FlatFace"
    sc_sk.addGeometry(Part.Circle(App.Vector(0, 0, 0), App.Vector(0, 0, 1), vs.ViseScrewDia.Value / 2.0), False)
    add_pad(screw_body, "ScrewShaftPad", sc_sk, "540.0 mm", reversed_pad=True)
    hub_sk = screw_body.newObject("Sketcher::SketchObject", "ScrewHubProfile")
    hub_sk.AttachmentSupport = [(screw_body.Origin.OriginFeatures[4], "")]  # XZ_Plane
    hub_sk.MapMode = "FlatFace"
    hub_sk.addGeometry(Part.Circle(App.Vector(0, 0, 0), App.Vector(0, 0, 1), 44.45), False)
    add_pad(screw_body, "ScrewHubPad", hub_sk, "65.0 mm", reversed_pad=False)
    set_color(screw_body, (0.45, 0.45, 0.48))

    handle_body = doc.addObject("PartDesign::Body", "ViseHandle_Body")
    parts_grp.addObject(handle_body)
    hd_sk = handle_body.newObject("Sketcher::SketchObject", "HandleProfile")
    hd_sk.AttachmentSupport = [(handle_body.Origin.OriginFeatures[3], "")]  # XY_Plane
    hd_sk.MapMode = "FlatFace"
    hd_sk.addGeometry(Part.Circle(App.Vector(0, 0, 0), App.Vector(0, 0, 1), 14.3), False)
    add_pad(handle_body, "HandlePad", hd_sk, "Parameters.ViseHandleLen", symmetric=True)
    set_color(handle_body, (0.58, 0.38, 0.22))

    # Hide template bodies that are only instantiated via App::Link inside assemblies
    for tmpl in (leg_body, short_top_body, mid_short_body, bot_short_body,
                 chop_body, screw_body, handle_body):
        tmpl.Visibility = False

    # 10. FreeCAD 1.1 Assembly: LegAssembly_Left (Assembly::AssemblyObject + JointGroup)
    leg_asm_left = doc.addObject("Assembly::AssemblyObject", "LegAssembly_Left")
    leg_joints = doc.addObject("Assembly::JointGroup", "Joints")
    leg_asm_left.addObject(leg_joints)

    def add_link(parent, name: str, target, placement: App.Placement, rgb=None):
        lnk = doc.addObject("App::Link", name)
        lnk.LinkedObject = target
        lnk.Placement = placement
        parent.addObject(lnk)
        if rgb is not None:
            set_color(lnk, rgb)
        return lnk

    leg_fl = add_link(leg_asm_left, "Leg_FL", leg_body, App.Placement(), (0.68, 0.50, 0.34))
    leg_bl = add_link(
        leg_asm_left, "Leg_BL", leg_body,
        App.Placement(App.Vector(0, vs.BenchDepth.Value - vs.LegThickness.Value, 0), App.Rotation()),
        (0.68, 0.50, 0.34),
    )
    leg_bl.setExpression("Placement.Base.y", "Parameters.BenchDepth - Parameters.LegThickness")

    st_link = add_link(leg_asm_left, "ShortTopStretcher_L", short_top_body, App.Placement(), (0.65, 0.47, 0.31))
    ms_link = add_link(leg_asm_left, "MidShortStretcher_L", mid_short_body, App.Placement(), (0.65, 0.47, 0.31))
    bs_link = add_link(leg_asm_left, "ShortBottomStretcher_L", bot_short_body, App.Placement(), (0.65, 0.47, 0.31))

    g_leg = leg_joints.newObject("App::FeaturePython", "Ground_Leg_FL")
    JointObject.GroundedJoint(g_leg, leg_fl)

    leg_asm_left.Placement = App.Placement(App.Vector(vs.LeftOverhang.Value, 0, 0), App.Rotation())
    leg_asm_left.setExpression("Placement.Base.x", "Parameters.LeftOverhang")

    # Right LegAssembly: App::Link to LegAssembly_Left rotated 180 deg around Z!
    # Rotating 180 deg around Z flips +X -> -X (mirroring the 15-deg splay outward to +X)
    # and shifts Y in [0..BenchDepth] -> [-BenchDepth..0], so we translate by (LeftOverhang + TrestleSpanBottom, BenchDepth, 0).
    leg_asm_right = doc.addObject("App::Link", "LegAssembly_Right")
    leg_asm_right.LinkedObject = leg_asm_left
    leg_asm_right.Placement = App.Placement(
        App.Vector(vs.LeftOverhang.Value + vs.TrestleSpanBottom.Value, vs.BenchDepth.Value, 0),
        App.Rotation(App.Vector(0, 0, 1), 180),
    )
    leg_asm_right.setExpression("Placement.Base.x", "Parameters.LeftOverhang + Parameters.TrestleSpanBottom")
    leg_asm_right.setExpression("Placement.Base.y", "Parameters.BenchDepth")

    # 11. FreeCAD 1.1 Assembly: LegVise (Assembly::AssemblyObject + JointGroup)
    vise_asm = doc.addObject("Assembly::AssemblyObject", "LegVise")
    vise_joints = doc.addObject("Assembly::JointGroup", "Joints")
    vise_asm.addObject(vise_joints)

    chop_lnk = add_link(vise_asm, "Chop", chop_body, App.Placement(), (0.74, 0.58, 0.40))
    screw_lnk = add_link(
        vise_asm, "Screw", screw_body,
        App.Placement(
            App.Vector(vs.ViseChopW.Value / 2.0, 0.0, vs.ViseScrewZ.Value - vs.LongStretcherZ.Value),
            App.Rotation(),
        ),
        (0.45, 0.45, 0.48),
    )
    handle_lnk = add_link(
        vise_asm, "Handle", handle_body,
        App.Placement(
            App.Vector(vs.ViseChopW.Value / 2.0, -32.0, vs.ViseScrewZ.Value - vs.LongStretcherZ.Value),
            App.Rotation(App.Vector(0, 1, 0), 15),
        ),
        (0.58, 0.38, 0.22),
    )
    g_vise = vise_joints.newObject("App::FeaturePython", "Ground_Chop")
    JointObject.GroundedJoint(g_vise, chop_lnk)

    vise_asm.Placement = App.Placement(
        App.Vector(vs.ViseX.Value, -vs.ViseChopThick.Value, vs.BenchHeight.Value - vs.ViseChopH.Value),
        App.Rotation(),
    )
    vise_asm.setExpression("Placement.Base.x", "Parameters.ViseX")
    vise_asm.setExpression("Placement.Base.y", "-Parameters.ViseChopThick")
    vise_asm.setExpression("Placement.Base.z", "Parameters.BenchHeight - Parameters.ViseChopH")

    # 12. 4x TuskWedge instances (App::Link) seated in the long-stretcher mortises outside the splayed legs
    wedges_grp = doc.addObject("App::DocumentObjectGroup", "TuskWedges")
    wedge_specs = [
        ("TuskWedge_FL", "Parameters.LeftOverhang + Parameters.LongStretcherZ * tan(Parameters.LegSplayAngle) - 52 mm",
         "15.875 mm", "Parameters.LongStretcherZ + Parameters.LongStretcherH + 60 mm", -15.0),
        ("TuskWedge_BL", "Parameters.LeftOverhang + Parameters.LongStretcherZ * tan(Parameters.LegSplayAngle) - 52 mm",
         "Parameters.BenchDepth - Parameters.BackStretcherThick + 15.875 mm", "Parameters.LongStretcherZ + Parameters.LongStretcherH + 60 mm", -15.0),
        ("TuskWedge_FR", "Parameters.LeftOverhang + Parameters.TrestleSpanBottom - Parameters.LongStretcherZ * tan(Parameters.LegSplayAngle) + 2 mm",
         "15.875 mm", "Parameters.LongStretcherZ + Parameters.LongStretcherH + 60 mm", 15.0),
        ("TuskWedge_BR", "Parameters.LeftOverhang + Parameters.TrestleSpanBottom - Parameters.LongStretcherZ * tan(Parameters.LegSplayAngle) + 2 mm",
         "Parameters.BenchDepth - Parameters.BackStretcherThick + 15.875 mm", "Parameters.LongStretcherZ + Parameters.LongStretcherH + 60 mm", 15.0),
    ]
    for w_name, wx, wy, wz, tilt in wedge_specs:
        wl = doc.addObject("App::Link", w_name)
        wl.LinkedObject = wedge_body
        wl.Placement = App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(0, 1, 0), tilt))
        wl.setExpression("Placement.Base.x", wx)
        wl.setExpression("Placement.Base.y", wy)
        wl.setExpression("Placement.Base.z", wz)
        set_color(wl, (0.52, 0.32, 0.18))
        wedges_grp.addObject(wl)

    # 13. Top-level App::Part organizing the Moravian Workbench
    bench_part = doc.addObject("App::Part", "MoravianWorkbench")
    for obj in (
        top_body, tray_body,
        leg_asm_left, leg_asm_right,
        front_stretcher, back_stretcher,
        backer_body, vise_asm, wedges_grp,
    ):
        bench_part.addObject(obj)

    doc.recompute()
    return doc


def verify_model(doc: App.Document) -> None:
    errors = []
    solid_count = 0
    for obj in doc.Objects:
        if hasattr(obj, "State") and "Invalid" in str(obj.State):
            errors.append(f"{obj.Name}: {obj.State}")
        if obj.TypeId == "PartDesign::Body":
            sh = obj.Shape
            if sh.isNull() or not sh.isValid():
                errors.append(f"{obj.Name}: invalid shape")
            else:
                solid_count += len(sh.Solids)
    if errors:
        for err in errors:
            print("VERIFY ERROR:", err)
        raise RuntimeError("Model verification failed: " + "; ".join(errors))
    print(f"Verified {solid_count} valid PartDesign solids, 0 errors.")

    # Parametricity check: tweak BenchLength (+300 mm) and BenchHeight (+50 mm), recompute, verify update
    vs = doc.getObject("Parameters")
    orig_len = vs.BenchLength.Value
    orig_ht = vs.BenchHeight.Value

    vs.BenchLength = orig_len + 300.0
    vs.BenchHeight = orig_ht + 50.0
    doc.recompute()

    top_bb = doc.getObject("Top_Body").Shape.BoundBox
    leg_bb = doc.getObject("Leg_Body").Shape.BoundBox
    right_asm = doc.getObject("LegAssembly_Right")
    if abs(top_bb.XLength - (orig_len + 300.0)) > 0.1:
        raise RuntimeError(f"Top_Body did not resize: {top_bb.XLength}")
    if abs(leg_bb.ZLength - (orig_ht + 50.0 - vs.TopThickness.Value)) > 0.1:
        raise RuntimeError(f"Leg_Body did not resize in height: {leg_bb.ZLength}")
    expected_right_x = vs.LeftOverhang.Value + (orig_len + 300.0 - vs.LeftOverhang.Value - vs.RightOverhang.Value)
    if abs(right_asm.Placement.Base.x - expected_right_x) > 0.1:
        raise RuntimeError(f"LegAssembly_Right did not follow BenchLength: {right_asm.Placement.Base.x}")
    print(
        f"Parametricity check passed: BenchLength {orig_len:.1f}->{orig_len+300:.1f} mm, "
        f"BenchHeight {orig_ht:.1f}->{orig_ht+50:.1f} mm."
    )

    # Restore nominal dimensions
    vs.BenchLength = orig_len
    vs.BenchHeight = orig_ht
    doc.recompute()


def setup_gui_view(doc: App.Document) -> None:
    if not App.GuiUp:
        return
    import FreeCADGui as Gui
    from PySide import QtWidgets

    # Hide construction skeletons so the render is crisp
    for name in ("MasterSideSkeleton", "MasterEndSkeleton"):
        obj = doc.getObject(name)
        if obj and obj.ViewObject:
            obj.ViewObject.Visibility = False

    view = Gui.activeDocument().activeView()
    view.setCameraType("Orthographic")
    view.viewIsometric()
    QtWidgets.QApplication.processEvents()
    view.fitAll()
    QtWidgets.QApplication.processEvents()


def main() -> None:
    doc = build_model()
    verify_model(doc)
    doc.saveAs(str(FCSTD_PATH))
    print(f"Saved {FCSTD_PATH} ({len(doc.Objects)} objects)")
    setup_gui_view(doc)


if __name__ == "__main__":
    main()

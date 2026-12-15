#!/usr/bin/env python3
"""Build a parametric FreeCAD 1.1.4 reference model of William's Moravian Workbench.

Matches the exact woodworking geometry and joinery of `Portable Moravian Bench` in
`/Users/Will/Documents/SketchUp/Moravian Workbench.skp`:
  - App::VarSet (Parameters) for all driving woodworking dimensions (mm, exact imperial)
  - Master Sketcher skeletons (MasterSideSkeleton on XZ, MasterEndSkeleton on YZ)
    with driven reference dimensions that feed downstream bodies and assemblies
  - PartDesign::Body for every unique timber/hardware part, with every Sketcher
    profile 100% fully constrained and expression-driven
  - Leg-aligned local sketch planes (rotated by LegSplayAngle) for the 15-deg splayed
    leg bridle, mid-stretcher through-mortise, and half-blind dovetail bottom rail
  - Part::Mirroring (Leg_Mirrored) for the Y-mirrored back leg so front and back
    long-stretcher tenons and bottom dovetail tails seat cleanly on both sides
  - FreeCAD 1.1 Assembly::AssemblyObject + Assembly::JointGroup for LegAssembly_Left
    and LegVise, plus App::Link for the 180-deg rotated LegAssembly_Right and 4x
    angled TuskWedge instances
  - Top-level App::Part (MoravianWorkbench) organizing the whole bench

Run via:
  python3 tools/freecad_probe.py probes/freecad-models/moravian-workbench/build.py
"""

from __future__ import annotations

import math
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


SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[2]
FCSTD_PATH = REPO_ROOT / "04_Napkin_Drawings" / "moravian-workbench.FCStd"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def add_var(vs, group: str, name: str, prop_type: str, value, doc_str: str = "") -> None:
    if not hasattr(vs, name):
        vs.addProperty(prop_type, name, group, doc_str)
    setattr(vs, name, value)


def _body_plane(body, plane_name: str):
    plane_map = {"XY_Plane": 3, "XZ_Plane": 4, "YZ_Plane": 5}
    return body.Origin.OriginFeatures[plane_map[plane_name]]


def new_sketch(body, name: str, plane_name: str):
    sk = body.newObject("Sketcher::SketchObject", name)
    sk.AttachmentSupport = [(_body_plane(body, plane_name), "")]
    sk.MapMode = "FlatFace"
    return sk


def make_rect_sketch(
    body,
    name: str,
    plane_name: str,
    x0_expr: str,
    y0_expr: str,
    w_expr: str,
    h_expr: str,
    init_rect: tuple[float, float, float, float] = (0.0, 0.0, 100.0, 100.0),
):
    """Create a fully constrained axis-aligned rectangle sketch on a body plane."""
    sk = new_sketch(body, name, plane_name)
    x0, y0, w, h = init_rect
    g0 = sk.addGeometry(Part.LineSegment(App.Vector(x0, y0, 0), App.Vector(x0 + w, y0, 0)), False)
    g1 = sk.addGeometry(Part.LineSegment(App.Vector(x0 + w, y0, 0), App.Vector(x0 + w, y0 + h, 0)), False)
    g2 = sk.addGeometry(Part.LineSegment(App.Vector(x0 + w, y0 + h, 0), App.Vector(x0, y0 + h, 0)), False)
    g3 = sk.addGeometry(Part.LineSegment(App.Vector(x0, y0 + h, 0), App.Vector(x0, y0, 0)), False)

    sk.addConstraint([
        Sketcher.Constraint("Coincident", g0, 2, g1, 1),
        Sketcher.Constraint("Coincident", g1, 2, g2, 1),
        Sketcher.Constraint("Coincident", g2, 2, g3, 1),
        Sketcher.Constraint("Coincident", g3, 2, g0, 1),
        Sketcher.Constraint("Horizontal", g0),
        Sketcher.Constraint("Horizontal", g2),
        Sketcher.Constraint("Vertical", g1),
        Sketcher.Constraint("Vertical", g3),
    ])

    c_x = sk.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, g0, 1, x0))
    c_y = sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, g0, 1, y0))
    c_w = sk.addConstraint(Sketcher.Constraint("DistanceX", g0, 1, g0, 2, w))
    c_h = sk.addConstraint(Sketcher.Constraint("DistanceY", g1, 1, g1, 2, h))

    sk.setExpression(f"Constraints[{c_x}]", x0_expr)
    sk.setExpression(f"Constraints[{c_y}]", y0_expr)
    sk.setExpression(f"Constraints[{c_w}]", w_expr)
    sk.setExpression(f"Constraints[{c_h}]", h_expr)
    return sk


def add_constrained_polygon(
    sk,
    pts_exprs: list[tuple[float, float, str, str]],
) -> list[int]:
    """Add a closed polygon whose every vertex (x, y) is constrained via expressions."""
    n = len(pts_exprs)
    geoms = []
    for i in range(n):
        x1, y1, _, _ = pts_exprs[i]
        x2, y2, _, _ = pts_exprs[(i + 1) % n]
        g = sk.addGeometry(Part.LineSegment(App.Vector(x1, y1, 0), App.Vector(x2, y2, 0)), False)
        geoms.append(g)
    for i in range(n):
        sk.addConstraint(Sketcher.Constraint("Coincident", geoms[i], 2, geoms[(i + 1) % n], 1))
    for i, (xv, yv, x_expr, y_expr) in enumerate(pts_exprs):
        cx = sk.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, geoms[i], 1, xv))
        cy = sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, geoms[i], 1, yv))
        sk.setExpression(f"Constraints[{cx}]", x_expr)
        sk.setExpression(f"Constraints[{cy}]", y_expr)
    return geoms


def make_regular_polygon_sketch(
    body,
    name: str,
    plane_name: str,
    sides: int,
    radius_init: float,
    radius_expr: str,
    phase_deg: float = 0.0,
    orient_edge_idx: int = 0,
    orient_type: str = "Vertical",
):
    """Create a fully constrained regular N-gon centered at origin on a body plane."""
    sk = new_sketch(body, name, plane_name)
    cc = sk.addGeometry(Part.Circle(App.Vector(0, 0, 0), App.Vector(0, 0, 1), radius_init), True)
    sk.addConstraint(Sketcher.Constraint("Coincident", cc, 3, -1, 1))
    c_r = sk.addConstraint(Sketcher.Constraint("Radius", cc, radius_init))
    sk.setExpression(f"Constraints[{c_r}]", radius_expr)

    geoms = []
    for i in range(sides):
        a1 = math.radians(phase_deg + i * 360.0 / sides)
        a2 = math.radians(phase_deg + (i + 1) * 360.0 / sides)
        p1 = App.Vector(radius_init * math.cos(a1), radius_init * math.sin(a1), 0)
        p2 = App.Vector(radius_init * math.cos(a2), radius_init * math.sin(a2), 0)
        geoms.append(sk.addGeometry(Part.LineSegment(p1, p2), False))

    for i in range(sides):
        sk.addConstraint(Sketcher.Constraint("Coincident", geoms[i], 2, geoms[(i + 1) % sides], 1))
        sk.addConstraint(Sketcher.Constraint("PointOnObject", geoms[i], 1, cc))
        if i > 0:
            sk.addConstraint(Sketcher.Constraint("Equal", geoms[0], geoms[i]))
    sk.addConstraint(Sketcher.Constraint(orient_type, geoms[orient_edge_idx]))
    return sk


def add_pad(
    body,
    name: str,
    sketch,
    length_expr: str,
    reversed_pad: bool = False,
    symmetric: bool = False,
):
    pad = body.newObject("PartDesign::Pad", name)
    pad.Profile = sketch
    pad.Type = "Length"
    pad.Reversed = reversed_pad
    if symmetric:
        pad.SideType = "Symmetric"
    pad.setExpression("Length", length_expr)
    sketch.Visibility = False
    return pad


def add_pocket(
    body,
    name: str,
    sketch,
    length_expr: str = "100 mm",
    through_all: bool = False,
    symmetric: bool = False,
    reversed_cut: bool = False,
):
    pkt = body.newObject("PartDesign::Pocket", name)
    pkt.Profile = sketch
    pkt.Type = "ThroughAll" if through_all else "Length"
    if symmetric:
        pkt.SideType = "Symmetric"
    pkt.Reversed = reversed_cut
    if not through_all:
        pkt.setExpression("Length", length_expr)
    sketch.Visibility = False
    return pkt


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

    # -----------------------------------------------------------------------
    # 1. Driving Parameters (App::VarSet)
    # -----------------------------------------------------------------------
    vs = doc.addObject("App::VarSet", "Parameters")

    # Bench overall (exact imperial from SketchUp `Portable Moravian Bench`)
    add_var(vs, "Bench", "BenchLength", "App::PropertyLength", 2235.2, "88 in")
    add_var(vs, "Bench", "TopWidth", "App::PropertyLength", 355.6, "14 in")
    add_var(vs, "Bench", "TrayWidth", "App::PropertyLength", 254.0, "10 in")
    add_var(vs, "Bench", "TrayWall", "App::PropertyLength", 25.4, "1.0 in tool tray wall & floor")
    add_var(vs, "Bench", "TopThickness", "App::PropertyLength", 88.9, "3.5 in")
    add_var(vs, "Bench", "BenchHeight", "App::PropertyLength", 914.4, "36 in")

    add_var(vs, "Bench", "BenchDepth", "App::PropertyLength", 609.6, "TopWidth + TrayWidth (24 in)")
    vs.setExpression("BenchDepth", "TopWidth + TrayWidth")
    add_var(vs, "Bench", "LegHeight", "App::PropertyLength", 825.5, "BenchHeight - TopThickness (32.5 in)")
    vs.setExpression("LegHeight", "BenchHeight - TopThickness")

    # Trestle & 15-deg splayed legs
    add_var(vs, "Trestle", "LegSplayAngle", "App::PropertyAngle", 15.0, "15 deg splay in XZ")
    add_var(vs, "Trestle", "LegThickness", "App::PropertyLength", 79.375, "3.125 in (along Y)")
    add_var(vs, "Trestle", "LegStockWidth", "App::PropertyLength", 101.6, "4.0 in (perp to leg edges)")
    add_var(vs, "Trestle", "LeftOverhang", "App::PropertyLength", 79.187, "Outer left foot X from top left")
    add_var(vs, "Trestle", "RightOverhang", "App::PropertyLength", 430.792, "Outer right foot X from top right")

    add_var(vs, "Trestle", "TrestleSpanBottom", "App::PropertyLength", 1725.221, "Outer-to-outer at floor")
    vs.setExpression("TrestleSpanBottom", "BenchLength - LeftOverhang - RightOverhang")
    add_var(vs, "Trestle", "LegFootX", "App::PropertyLength", 105.184, "LegStockWidth / cos(LegSplayAngle)")
    vs.setExpression("LegFootX", "LegStockWidth / cos(LegSplayAngle)")
    add_var(vs, "Trestle", "LegSplayRun", "App::PropertyLength", 221.192, "LegHeight * tan(LegSplayAngle)")
    vs.setExpression("LegSplayRun", "LegHeight * tan(LegSplayAngle)")
    add_var(vs, "Trestle", "LegOuterLen", "App::PropertyLength", 854.620, "LegHeight / cos(LegSplayAngle)")
    vs.setExpression("LegOuterLen", "LegHeight / cos(LegSplayAngle)")
    add_var(vs, "Trestle", "LegInnerTopX", "App::PropertyLength", 405.563, "Inner-top X of left leg")
    vs.setExpression("LegInnerTopX", "LeftOverhang + LegFootX + LegSplayRun")

    # Short stretchers (all in leg-aligned (u, v) coordinates)
    add_var(vs, "ShortStretchers", "TopStretcherDrop", "App::PropertyLength", 72.788, "Along-leg drop from outer top")
    add_var(vs, "ShortStretchers", "TopStretcherU", "App::PropertyLength", 781.832, "Bottom face u of top stretcher")
    vs.setExpression("TopStretcherU", "LegOuterLen - TopStretcherDrop")
    add_var(vs, "ShortStretchers", "TopStretcherV0", "App::PropertyLength", 25.4, "1.0 in from outer leg face")
    add_var(vs, "ShortStretchers", "TopStretcherThick", "App::PropertyLength", 50.8, "2.0 in center beam")
    add_var(vs, "ShortStretchers", "TopStretcherTenonV0", "App::PropertyLength", 31.75, "1.25 in bridle tenon start")
    add_var(vs, "ShortStretchers", "TopStretcherTenonThick", "App::PropertyLength", 38.1, "1.5 in bridle tenon")

    add_var(vs, "ShortStretchers", "MidStretcherU", "App::PropertyLength", 488.145, "Bottom u of mid short stretcher")
    add_var(vs, "ShortStretchers", "MidStretcherW", "App::PropertyLength", 77.7875, "3.0625 in width along leg")
    add_var(vs, "ShortStretchers", "MidStretcherThick", "App::PropertyLength", 41.275, "1.625 in flush-outer beam")
    add_var(vs, "ShortStretchers", "MidStretcherTenonV0", "App::PropertyLength", 19.05, "0.75 in front shoulder")
    add_var(vs, "ShortStretchers", "MidStretcherTenonThick", "App::PropertyLength", 22.225, "0.875 in through-tenon")

    add_var(vs, "ShortStretchers", "BotStretcherU", "App::PropertyLength", 35.707, "Bottom u of dovetailed rail")
    add_var(vs, "ShortStretchers", "BotStretcherW", "App::PropertyLength", 65.0875, "2.5625 in rail width along leg")
    add_var(vs, "ShortStretchers", "BotStretcherThick", "App::PropertyLength", 25.4, "1.0 in flush-outer rail")
    add_var(vs, "ShortStretchers", "BotStretcherDovetailInset", "App::PropertyLength", 25.4, "1.0 in half-blind inset")
    add_var(vs, "ShortStretchers", "BotStretcherNeckW", "App::PropertyLength", 26.9875, "1.0625 in dovetail neck")
    add_var(vs, "ShortStretchers", "BotStretcherTailW", "App::PropertyLength", 58.7375, "2.3125 in dovetail tail")

    # Long stretchers
    add_var(vs, "LongStretchers", "LongStretcherZ", "App::PropertyLength", 184.369, "Bottom Z above floor")
    add_var(vs, "LongStretchers", "LongStretcherH", "App::PropertyLength", 101.6, "4.0 in tall")
    add_var(vs, "LongStretchers", "FrontStretcherThick", "App::PropertyLength", 69.85, "2.75 in")
    add_var(vs, "LongStretchers", "BackStretcherThick", "App::PropertyLength", 63.5, "2.50 in")
    add_var(vs, "LongStretchers", "TenonThick", "App::PropertyLength", 28.575, "1.125 in through-tenon")
    add_var(vs, "LongStretchers", "TenonFrontOffset", "App::PropertyLength", 15.875, "0.625 in outer cheek")
    add_var(vs, "LongStretchers", "TenonOverhang", "App::PropertyLength", 247.65, "9.75 in past inner leg bottom")
    add_var(vs, "LongStretchers", "LongStretcherX0", "App::PropertyLength", 233.772, "Left shoulder bottom X")
    vs.setExpression("LongStretcherX0", "LeftOverhang + LegFootX + LongStretcherZ * tan(LegSplayAngle)")
    add_var(vs, "LongStretchers", "LongShoulderSpan", "App::PropertyLength", 1416.050, "Bottom inner-to-inner span")
    vs.setExpression(
        "LongShoulderSpan",
        "TrestleSpanBottom - 2 * LegFootX - 2 * LongStretcherZ * tan(LegSplayAngle)",
    )
    add_var(vs, "LongStretchers", "LongShoulderShift", "App::PropertyLength", 27.224, "Top shoulder inward shift")
    vs.setExpression("LongShoulderShift", "LongStretcherH * tan(LegSplayAngle)")

    # Tusk wedges & angled wedge mortises
    add_var(vs, "Wedge", "WedgeLength", "App::PropertyLength", 222.25, "8.75 in straight inner edge")
    add_var(vs, "Wedge", "WedgeThick", "App::PropertyLength", 9.525, "0.375 in (centered in 1.125 in tenon)")
    add_var(vs, "Wedge", "WedgeTopW", "App::PropertyLength", 50.8, "2.0 in max width")
    add_var(vs, "Wedge", "WedgeHeadFlat", "App::PropertyLength", 22.225, "0.875 in straight flat before taper")
    add_var(vs, "Wedge", "WedgeSharpTipW", "App::PropertyLength", 34.925, "1.375 in unfilleted tip width (5/8 in taper)")
    add_var(vs, "Wedge", "WedgeTopFilletR", "App::PropertyLength", 11.1125, "7/16 in top outer fillet")
    add_var(vs, "Wedge", "WedgeBotFilletR", "App::PropertyLength", 10.04, "Bottom outer fillet radius")
    add_var(vs, "Wedge", "WedgeDrawClearance", "App::PropertyLength", 4.7625, "3/16 in mortise drawbore inset into leg")
    add_var(vs, "Wedge", "WedgeAboveStretcher", "App::PropertyLength", 65.181, "Wedge top-inner Z above stretcher top")

    add_var(vs, "Wedge", "WedgeTaperSlope", "App::PropertyFloat", 0.079365, "Taper slope dp/da (unitless)")
    vs.setExpression("WedgeTaperSlope", "(WedgeTopW - WedgeSharpTipW) / (WedgeLength - WedgeHeadFlat)")
    add_var(vs, "Wedge", "WedgeTopZ", "App::PropertyLength", 351.150, "World Z of wedge top-inner corner")
    vs.setExpression("WedgeTopZ", "LongStretcherZ + LongStretcherH + WedgeAboveStretcher")
    add_var(vs, "Wedge", "WedgeLeftTopX", "App::PropertyLength", 173.277, "World X of left wedge top-inner corner")
    vs.setExpression("WedgeLeftTopX", "LeftOverhang + WedgeTopZ * tan(LegSplayAngle)")
    add_var(vs, "Wedge", "WedgeRightTopX", "App::PropertyLength", 1710.318, "World X of right wedge top-inner corner")
    vs.setExpression("WedgeRightTopX", "LeftOverhang + TrestleSpanBottom - WedgeTopZ * tan(LegSplayAngle)")

    # Exact parametric distance from stretcher local X=0 to left mortise outer wall at Z_loc=0 and Z_loc=LongStretcherH
    add_var(vs, "Wedge", "WedgeAlongBot", "App::PropertyLength", 182.89, "Wedge edge coord a at stretcher bottom")
    vs.setExpression(
        "WedgeAlongBot",
        "(LongStretcherH + WedgeAboveStretcher + (WedgeTopW + WedgeTaperSlope * WedgeHeadFlat) * sin(LegSplayAngle)) "
        "/ (cos(LegSplayAngle) + WedgeTaperSlope * sin(LegSplayAngle))",
    )
    add_var(vs, "Wedge", "WedgeAlongTop", "App::PropertyLength", 79.89, "Wedge edge coord a at stretcher top")
    vs.setExpression(
        "WedgeAlongTop",
        "(WedgeAboveStretcher + (WedgeTopW + WedgeTaperSlope * WedgeHeadFlat) * sin(LegSplayAngle)) "
        "/ (cos(LegSplayAngle) + WedgeTaperSlope * sin(LegSplayAngle))",
    )
    add_var(vs, "Wedge", "WedgeMortiseBotDist", "App::PropertyLength", 144.577, "Left mortise outer-wall -X at Z_loc=0")
    vs.setExpression(
        "WedgeMortiseBotDist",
        "LegFootX - (LongStretcherH + WedgeAboveStretcher) * tan(LegSplayAngle) "
        "+ WedgeAlongBot * sin(LegSplayAngle) "
        "+ (WedgeTopW - WedgeTaperSlope * (WedgeAlongBot - WedgeHeadFlat)) * cos(LegSplayAngle)",
    )
    add_var(vs, "Wedge", "WedgeMortiseTopDist", "App::PropertyLength", 125.816, "Left mortise outer-wall -X at Z_loc=H")
    vs.setExpression(
        "WedgeMortiseTopDist",
        "LegFootX - (LongStretcherH + WedgeAboveStretcher) * tan(LegSplayAngle) "
        "+ WedgeAlongTop * sin(LegSplayAngle) "
        "+ (WedgeTopW - WedgeTaperSlope * (WedgeAlongTop - WedgeHeadFlat)) * cos(LegSplayAngle)",
    )

    # Leg Vise & Backer
    add_var(vs, "Vise", "ViseX", "App::PropertyLength", 321.696, "Left edge of leg vise chop")
    add_var(vs, "Vise", "ViseChopW", "App::PropertyLength", 203.2, "8.0 in chop width")
    add_var(vs, "Vise", "ViseChopThick", "App::PropertyLength", 63.5, "2.5 in chop thickness")
    add_var(vs, "Vise", "ViseChopH", "App::PropertyLength", 730.031, "BenchHeight - LongStretcherZ")
    vs.setExpression("ViseChopH", "BenchHeight - LongStretcherZ")
    add_var(vs, "Vise", "ViseChopBotTaper", "App::PropertyLength", 25.4, "1.0 in bottom side taper each side")
    add_var(vs, "Vise", "ViseChopBotTaperH", "App::PropertyLength", 165.1, "6.5 in bottom taper height")
    add_var(vs, "Vise", "ViseChopTopBevelH", "App::PropertyLength", 41.048, "Top front bevel Z drop")
    add_var(vs, "Vise", "ViseChopTopSideBevelH", "App::PropertyLength", 165.1, "6.5 in top side corner bevel Z drop")
    add_var(vs, "Vise", "ViseChopTopBevelInset", "App::PropertyLength", 19.085, "0.75 in top front chamfer X inset")
    add_var(vs, "Vise", "ViseChopTopThick", "App::PropertyLength", 31.75, "1.25 in flat thickness at chop top")

    add_var(vs, "Vise", "ViseGuideW", "App::PropertyLength", 25.4, "1.0 in parallel guide bar width")
    add_var(vs, "Vise", "ViseGuideH", "App::PropertyLength", 50.8, "2.0 in parallel guide bar height")
    add_var(vs, "Vise", "ViseGuideLen", "App::PropertyLength", 457.2, "18.0 in parallel guide bar length")

    add_var(vs, "Vise", "ViseScrewDrop", "App::PropertyLength", 228.6, "9.0 in below benchtop")
    add_var(vs, "Vise", "ViseScrewZ", "App::PropertyLength", 685.8, "27.0 in center Z of vise screw")
    vs.setExpression("ViseScrewZ", "BenchHeight - ViseScrewDrop")
    add_var(vs, "Vise", "ViseScrewDia", "App::PropertyLength", 57.15, "2.25 in wooden vise screw shaft")
    add_var(vs, "Vise", "ViseScrewShaftLen", "App::PropertyLength", 469.9, "18.5 in shaft length")
    add_var(vs, "Vise", "ViseScrewPitch", "App::PropertyLength", 12.7, "0.5 in (2 TPI) wooden vise thread pitch")
    add_var(vs, "Vise", "ViseScrewThreadDepth", "App::PropertyLength", 6.35, "0.25 in radial thread depth (1.75 in minor dia)")
    add_var(vs, "Vise", "ViseScrewRootFlat", "App::PropertyLength", 2.0, "Flat thread root width for wooden thread")
    add_var(vs, "Vise", "ViseScrewGrooveOuterW", "App::PropertyLength", 10.2, "Groove width 1 mm outside major radius (< pitch)")
    add_var(vs, "Vise", "ViseHubAcrossCorners", "App::PropertyLength", 95.25, "3.75 in hex hub across corners")
    add_var(vs, "Vise", "ViseHubLen", "App::PropertyLength", 114.3, "4.5 in hex hub length")
    add_var(vs, "Vise", "ViseHandleLen", "App::PropertyLength", 428.625, "16.875 in octagonal handle bar")
    add_var(vs, "Vise", "ViseHandleDia", "App::PropertyLength", 34.925, "1.375 in octagon circumdiameter")
    add_var(vs, "Vise", "ViseHandleHubBoreDia", "App::PropertyLength", 35.0, "Hub through-bore with clearance")
    add_var(vs, "Vise", "ViseHandleAngle", "App::PropertyAngle", 30.0, "30 deg tilt through hex hub")
    add_var(vs, "Vise", "ViseHandleTopExt", "App::PropertyLength", 77.757, "Handle protrusion above hub center")

    add_var(vs, "Vise", "BackerLeftOffset", "App::PropertyLength", 6.35, "0.25 in left of chop")
    add_var(vs, "Vise", "BackerRightOffset", "App::PropertyLength", 12.7, "0.5 in right of chop")
    add_var(vs, "Vise", "BackerLeftX", "App::PropertyLength", 315.346, "Left X of Backer")
    vs.setExpression("BackerLeftX", "ViseX - BackerLeftOffset")
    add_var(vs, "Vise", "BackerWidth", "App::PropertyLength", 222.25, "8.75 in Backer width")
    vs.setExpression("BackerWidth", "ViseChopW + BackerLeftOffset + BackerRightOffset")
    add_var(vs, "Vise", "BackerTenonY0", "App::PropertyLength", 25.4, "1.0 in tenon Y start")
    add_var(vs, "Vise", "BackerTenonThick", "App::PropertyLength", 19.05, "0.75 in tenon thickness")
    add_var(vs, "Vise", "BackerTopTenonH", "App::PropertyLength", 18.57, "Top tenon protrusion into Top")
    add_var(vs, "Vise", "BackerBotTenonH", "App::PropertyLength", 19.05, "0.75 in bottom tenons into FrontStretcher")
    add_var(vs, "Vise", "BackerMortiseDepth", "App::PropertyLength", 22.225, "0.875 in mortise depth")
    add_var(vs, "Vise", "BackerLeftKneeZ", "App::PropertyLength", 488.805, "Z where Backer meets left leg inner face")
    vs.setExpression("BackerLeftKneeZ", "(BackerLeftX - LeftOverhang - LegFootX) / tan(LegSplayAngle)")

    doc.recompute()

    # -----------------------------------------------------------------------
    # 2. Master Skeleton Sketches (top-down driving geometry)
    # -----------------------------------------------------------------------
    sk_side = doc.addObject("Sketcher::SketchObject", "MasterSideSkeleton")
    sk_side.Placement = App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(1, 0, 0), 90))

    # Benchtop rectangle in XZ (X in [0..BenchLength], Z in [LegHeight..BenchHeight])
    l_top_b = sk_side.addGeometry(Part.LineSegment(App.Vector(0, 825.5, 0), App.Vector(2235.2, 825.5, 0)), False)
    l_top_r = sk_side.addGeometry(Part.LineSegment(App.Vector(2235.2, 825.5, 0), App.Vector(2235.2, 914.4, 0)), False)
    l_top_t = sk_side.addGeometry(Part.LineSegment(App.Vector(2235.2, 914.4, 0), App.Vector(0, 914.4, 0)), False)
    l_top_l = sk_side.addGeometry(Part.LineSegment(App.Vector(0, 914.4, 0), App.Vector(0, 825.5, 0)), False)
    sk_side.addConstraint([
        Sketcher.Constraint("Coincident", l_top_b, 2, l_top_r, 1),
        Sketcher.Constraint("Coincident", l_top_r, 2, l_top_t, 1),
        Sketcher.Constraint("Coincident", l_top_t, 2, l_top_l, 1),
        Sketcher.Constraint("Coincident", l_top_l, 2, l_top_b, 1),
        Sketcher.Constraint("Horizontal", l_top_b),
        Sketcher.Constraint("Horizontal", l_top_t),
        Sketcher.Constraint("Vertical", l_top_r),
        Sketcher.Constraint("Vertical", l_top_l),
        Sketcher.Constraint("DistanceX", -1, 1, l_top_b, 1, 0.0),
    ])
    c_lh = sk_side.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, l_top_b, 1, 825.5))
    c_bl = sk_side.addConstraint(Sketcher.Constraint("DistanceX", l_top_b, 1, l_top_b, 2, 2235.2))
    c_tt = sk_side.addConstraint(Sketcher.Constraint("DistanceY", l_top_r, 1, l_top_r, 2, 88.9))
    sk_side.renameConstraint(c_lh, "LegHeight")
    sk_side.renameConstraint(c_bl, "BenchLength")
    sk_side.renameConstraint(c_tt, "TopThickness")
    sk_side.setExpression(f"Constraints[{c_lh}]", "Parameters.LegHeight")
    sk_side.setExpression(f"Constraints[{c_bl}]", "Parameters.BenchLength")
    sk_side.setExpression(f"Constraints[{c_tt}]", "Parameters.TopThickness")

    # Left splayed leg outer & inner lines (constrained by stock width perp to edges & splay angle)
    l_lo = sk_side.addGeometry(Part.LineSegment(App.Vector(79.187, 0, 0), App.Vector(300.379, 825.5, 0)), False)
    l_li = sk_side.addGeometry(Part.LineSegment(App.Vector(184.371, 0, 0), App.Vector(405.563, 825.5, 0)), False)
    sk_side.addConstraint([
        Sketcher.Constraint("PointOnObject", l_lo, 1, -1),
        Sketcher.Constraint("PointOnObject", l_lo, 2, l_top_b),
        Sketcher.Constraint("PointOnObject", l_li, 1, -1),
        Sketcher.Constraint("PointOnObject", l_li, 2, l_top_b),
        Sketcher.Constraint("Parallel", l_lo, l_li),
    ])
    c_lo_x = sk_side.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, l_lo, 1, 79.187))
    c_lo_a = sk_side.addConstraint(Sketcher.Constraint("Angle", l_lo, 1, -2, 1, math.radians(15.0)))
    c_lw = sk_side.addConstraint(Sketcher.Constraint("Distance", l_lo, 1, l_li, 101.6))
    sk_side.setExpression(f"Constraints[{c_lo_x}]", "Parameters.LeftOverhang")
    sk_side.setExpression(f"Constraints[{c_lo_a}]", "Parameters.LegSplayAngle")
    sk_side.setExpression(f"Constraints[{c_lw}]", "Parameters.LegStockWidth")

    # Right splayed leg outer & inner lines
    l_ro = sk_side.addGeometry(Part.LineSegment(App.Vector(1804.408, 0, 0), App.Vector(1583.216, 825.5, 0)), False)
    l_ri = sk_side.addGeometry(Part.LineSegment(App.Vector(1699.224, 0, 0), App.Vector(1478.032, 825.5, 0)), False)
    sk_side.addConstraint([
        Sketcher.Constraint("PointOnObject", l_ro, 1, -1),
        Sketcher.Constraint("PointOnObject", l_ro, 2, l_top_b),
        Sketcher.Constraint("PointOnObject", l_ri, 1, -1),
        Sketcher.Constraint("PointOnObject", l_ri, 2, l_top_b),
        Sketcher.Constraint("Parallel", l_ro, l_ri),
    ])
    c_ro_x = sk_side.addConstraint(Sketcher.Constraint("DistanceX", l_lo, 1, l_ro, 1, 1725.221))
    c_ro_a = sk_side.addConstraint(Sketcher.Constraint("Angle", -2, 1, l_ro, 1, math.radians(15.0)))
    c_rw = sk_side.addConstraint(Sketcher.Constraint("Distance", l_ro, 1, l_ri, 101.6))
    sk_side.setExpression(f"Constraints[{c_ro_x}]", "Parameters.TrestleSpanBottom")
    sk_side.setExpression(f"Constraints[{c_ro_a}]", "Parameters.LegSplayAngle")
    sk_side.setExpression(f"Constraints[{c_rw}]", "Parameters.LegStockWidth")

    # Long stretcher shoulder-to-shoulder envelope lines between left & right inner leg lines
    l_sb = sk_side.addGeometry(Part.LineSegment(App.Vector(233.772, 184.369, 0), App.Vector(1649.822, 184.369, 0)), True)
    l_st = sk_side.addGeometry(Part.LineSegment(App.Vector(260.996, 285.969, 0), App.Vector(1622.599, 285.969, 0)), True)
    sk_side.addConstraint([
        Sketcher.Constraint("Horizontal", l_sb),
        Sketcher.Constraint("Horizontal", l_st),
        Sketcher.Constraint("PointOnObject", l_sb, 1, l_li),
        Sketcher.Constraint("PointOnObject", l_sb, 2, l_ri),
        Sketcher.Constraint("PointOnObject", l_st, 1, l_li),
        Sketcher.Constraint("PointOnObject", l_st, 2, l_ri),
    ])
    c_sbz = sk_side.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, l_sb, 1, 184.369))
    c_sh = sk_side.addConstraint(Sketcher.Constraint("DistanceY", l_sb, 1, l_st, 1, 101.6))
    sk_side.setExpression(f"Constraints[{c_sbz}]", "Parameters.LongStretcherZ")
    sk_side.setExpression(f"Constraints[{c_sh}]", "Parameters.LongStretcherH")

    # Named driven (reference) constraints exposing exact solved geometry to downstream bodies!
    ref_defs = [
        ("LegFootX", Sketcher.Constraint("DistanceX", l_lo, 1, l_li, 1, 105.184)),
        ("LegSplayRun", Sketcher.Constraint("DistanceX", l_lo, 1, l_lo, 2, 221.192)),
        ("LeftLegInnerTopX", Sketcher.Constraint("DistanceX", -1, 1, l_li, 2, 405.563)),
        ("LongShoulderBottomX0", Sketcher.Constraint("DistanceX", -1, 1, l_sb, 1, 233.772)),
        ("LongShoulderBottomSpan", Sketcher.Constraint("DistanceX", l_sb, 1, l_sb, 2, 1416.050)),
        ("LongShoulderTopSpan", Sketcher.Constraint("DistanceX", l_st, 1, l_st, 2, 1361.603)),
    ]
    for cname, constr in ref_defs:
        idx = sk_side.addConstraint(constr)
        sk_side.setDriving(idx, False)
        sk_side.renameConstraint(idx, cname)

    # MasterEndSkeleton (YZ end elevation: Top + ToolTray cross-section)
    sk_end = doc.addObject("Sketcher::SketchObject", "MasterEndSkeleton")
    sk_end.Placement = App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(1, 1, 1), 120))
    e_fb = sk_end.addGeometry(Part.LineSegment(App.Vector(0, 825.5, 0), App.Vector(355.6, 825.5, 0)), False)
    e_tb = sk_end.addGeometry(Part.LineSegment(App.Vector(355.6, 825.5, 0), App.Vector(609.6, 825.5, 0)), False)
    e_r = sk_end.addGeometry(Part.LineSegment(App.Vector(609.6, 825.5, 0), App.Vector(609.6, 914.4, 0)), False)
    e_t = sk_end.addGeometry(Part.LineSegment(App.Vector(609.6, 914.4, 0), App.Vector(0, 914.4, 0)), False)
    e_l = sk_end.addGeometry(Part.LineSegment(App.Vector(0, 914.4, 0), App.Vector(0, 825.5, 0)), False)
    sk_end.addConstraint([
        Sketcher.Constraint("Coincident", e_fb, 2, e_tb, 1),
        Sketcher.Constraint("Coincident", e_tb, 2, e_r, 1),
        Sketcher.Constraint("Coincident", e_r, 2, e_t, 1),
        Sketcher.Constraint("Coincident", e_t, 2, e_l, 1),
        Sketcher.Constraint("Coincident", e_l, 2, e_fb, 1),
        Sketcher.Constraint("Horizontal", e_fb),
        Sketcher.Constraint("Horizontal", e_tb),
        Sketcher.Constraint("Horizontal", e_t),
        Sketcher.Constraint("Vertical", e_r),
        Sketcher.Constraint("Vertical", e_l),
        Sketcher.Constraint("DistanceX", -1, 1, e_fb, 1, 0.0),
    ])
    c_ez = sk_end.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, e_fb, 1, 825.5))
    c_ew = sk_end.addConstraint(Sketcher.Constraint("DistanceX", e_fb, 1, e_fb, 2, 355.6))
    c_et = sk_end.addConstraint(Sketcher.Constraint("DistanceX", e_tb, 1, e_tb, 2, 254.0))
    c_eh = sk_end.addConstraint(Sketcher.Constraint("DistanceY", e_r, 1, e_r, 2, 88.9))
    sk_end.renameConstraint(c_ew, "TopWidth")
    sk_end.renameConstraint(c_et, "TrayWidth")
    sk_end.setExpression(f"Constraints[{c_ez}]", "Parameters.LegHeight")
    sk_end.setExpression(f"Constraints[{c_ew}]", "Parameters.TopWidth")
    sk_end.setExpression(f"Constraints[{c_et}]", "Parameters.TrayWidth")
    sk_end.setExpression(f"Constraints[{c_eh}]", "Parameters.TopThickness")
    c_ed = sk_end.addConstraint(Sketcher.Constraint("DistanceX", e_fb, 1, e_tb, 2, 609.6))
    sk_end.setDriving(c_ed, False)
    sk_end.renameConstraint(c_ed, "BenchDepth")

    doc.recompute()

    # -----------------------------------------------------------------------
    # 3. Top_Body (11 faces: slab + underside mortise for Backer top tenon)
    # -----------------------------------------------------------------------
    parts_grp = doc.addObject("App::DocumentObjectGroup", "Parts")

    top_body = doc.addObject("PartDesign::Body", "Top_Body")
    top_sk = make_rect_sketch(
        top_body, "TopProfile", "XY_Plane",
        "0 mm", "0 mm",
        "MasterSideSkeleton.Constraints.BenchLength",
        "MasterEndSkeleton.Constraints.TopWidth",
        (0.0, 0.0, 2235.2, 355.6),
    )
    add_pad(top_body, "TopPad", top_sk, "MasterSideSkeleton.Constraints.TopThickness")

    # Underside mortise for Backer's top tenon (X=[LegInnerTopX .. ViseX+ViseChopW], Y=[25.4..44.45], depth=22.225)
    top_mort_sk = make_rect_sketch(
        top_body, "BackerTopMortiseProfile", "XY_Plane",
        "MasterSideSkeleton.Constraints.LeftLegInnerTopX",
        "Parameters.BackerTenonY0",
        "Parameters.ViseX + Parameters.ViseChopW - MasterSideSkeleton.Constraints.LeftLegInnerTopX",
        "Parameters.BackerTenonThick",
        (405.563, 25.4, 119.333, 19.05),
    )
    add_pocket(top_body, "BackerTopMortiseCut", top_mort_sk, "Parameters.BackerMortiseDepth", reversed_cut=True)
    top_body.Placement = App.Placement(App.Vector(0, 0, vs.LegHeight.Value), App.Rotation())
    top_body.setExpression("Placement.Base.z", "MasterSideSkeleton.Constraints.LegHeight")
    set_color(top_body, (0.76, 0.60, 0.42))

    # -----------------------------------------------------------------------
    # 4. ToolTray_Body (12 faces: open front along Y=TopWidth, 1" walls & floor)
    # -----------------------------------------------------------------------
    tray_body = doc.addObject("PartDesign::Body", "ToolTray_Body")
    tray_sk = make_rect_sketch(
        tray_body, "TrayProfile", "XY_Plane",
        "0 mm", "0 mm",
        "MasterSideSkeleton.Constraints.BenchLength",
        "MasterEndSkeleton.Constraints.TrayWidth",
        (0.0, 0.0, 2235.2, 254.0),
    )
    add_pad(tray_body, "TrayPad", tray_sk, "MasterSideSkeleton.Constraints.TopThickness")
    tray_pkt_sk = make_rect_sketch(
        tray_body, "TrayPocketProfile", "XY_Plane",
        "Parameters.TrayWall", "-5 mm",
        "MasterSideSkeleton.Constraints.BenchLength - 2 * Parameters.TrayWall",
        "MasterEndSkeleton.Constraints.TrayWidth - Parameters.TrayWall + 5 mm",
        (25.4, -5.0, 2184.4, 233.6),
    )
    tray_pkt_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, vs.TopThickness.Value), App.Rotation())
    tray_pkt_sk.setExpression("AttachmentOffset.Base.z", "MasterSideSkeleton.Constraints.TopThickness")
    add_pocket(tray_body, "TrayRecess", tray_pkt_sk, "MasterSideSkeleton.Constraints.TopThickness - Parameters.TrayWall")
    tray_body.Placement = App.Placement(App.Vector(0, vs.TopWidth.Value, vs.LegHeight.Value), App.Rotation())
    tray_body.setExpression("Placement.Base.y", "MasterEndSkeleton.Constraints.TopWidth")
    tray_body.setExpression("Placement.Base.z", "MasterSideSkeleton.Constraints.LegHeight")
    set_color(tray_body, (0.72, 0.56, 0.38))

    # -----------------------------------------------------------------------
    # 5. Leg_Body (23 faces: 15-deg splayed leg + long through-mortise +
    #    top bridle slot + mid through-mortise + bottom half-blind dovetail)
    # -----------------------------------------------------------------------
    leg_body = doc.addObject("PartDesign::Body", "Leg_Body")
    parts_grp.addObject(leg_body)

    # Outer parallelogram in XZ_Plane (driven by MasterSideSkeleton!)
    leg_sk = new_sketch(leg_body, "LegProfile", "XZ_Plane")
    lg0 = leg_sk.addGeometry(Part.LineSegment(App.Vector(0, 0, 0), App.Vector(105.184, 0, 0)), False)
    lg1 = leg_sk.addGeometry(Part.LineSegment(App.Vector(105.184, 0, 0), App.Vector(326.376, 825.5, 0)), False)
    lg2 = leg_sk.addGeometry(Part.LineSegment(App.Vector(326.376, 825.5, 0), App.Vector(221.192, 825.5, 0)), False)
    lg3 = leg_sk.addGeometry(Part.LineSegment(App.Vector(221.192, 825.5, 0), App.Vector(0, 0, 0)), False)
    leg_sk.addConstraint([
        Sketcher.Constraint("Coincident", lg0, 2, lg1, 1),
        Sketcher.Constraint("Coincident", lg1, 2, lg2, 1),
        Sketcher.Constraint("Coincident", lg2, 2, lg3, 1),
        Sketcher.Constraint("Coincident", lg3, 2, lg0, 1),
        Sketcher.Constraint("Coincident", lg0, 1, -1, 1),
        Sketcher.Constraint("Horizontal", lg0),
        Sketcher.Constraint("Horizontal", lg2),
    ])
    c_lfw = leg_sk.addConstraint(Sketcher.Constraint("DistanceX", lg0, 1, lg0, 2, 105.184))
    c_ltw = leg_sk.addConstraint(Sketcher.Constraint("DistanceX", lg2, 2, lg2, 1, 105.184))
    c_lh = leg_sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, lg2, 2, 825.5))
    c_lsr = leg_sk.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, lg2, 2, 221.192))
    leg_sk.setExpression(f"Constraints[{c_lfw}]", "MasterSideSkeleton.Constraints.LegFootX")
    leg_sk.setExpression(f"Constraints[{c_ltw}]", "MasterSideSkeleton.Constraints.LegFootX")
    leg_sk.setExpression(f"Constraints[{c_lh}]", "MasterSideSkeleton.Constraints.LegHeight")
    leg_sk.setExpression(f"Constraints[{c_lsr}]", "MasterSideSkeleton.Constraints.LegSplayRun")
    add_pad(leg_body, "LegPad", leg_sk, "Parameters.LegThickness", reversed_pad=True)

    # 5a. Through-mortise in Leg for Long Stretcher tenon: Y=[15.875..44.450], Z=[184.369..285.969]
    #     XZ_Plane normal is -Y -> AttachmentOffset.z = -15.875 puts sketch at Y=+15.875;
    #     Pocket Reversed=False cuts along -normal = +Y to Y=+44.450 (enclosed mortise!).
    long_mort_sk = make_rect_sketch(
        leg_body, "LongTenonMortiseProfile", "XZ_Plane",
        "Parameters.LongStretcherZ * tan(Parameters.LegSplayAngle) - 10 mm",
        "Parameters.LongStretcherZ",
        "MasterSideSkeleton.Constraints.LegFootX + Parameters.LongStretcherH * tan(Parameters.LegSplayAngle) + 20 mm",
        "Parameters.LongStretcherH",
        (39.0, 184.369, 152.0, 101.6),
    )
    long_mort_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, -vs.TenonFrontOffset.Value), App.Rotation())
    long_mort_sk.setExpression("AttachmentOffset.Base.z", "-Parameters.TenonFrontOffset")
    add_pocket(leg_body, "LongTenonMortiseCut", long_mort_sk, "Parameters.TenonThick", reversed_cut=False)

    # 5b. Open-top through-bridle slot for ShortTopStretcher (leg-aligned XZ_Plane rotated -LegSplayAngle around Z)
    #     In this rotated plane: sketch x = v (across leg 0..101.6), sketch y = u (along leg), normal = -Y.
    bridle_sk = make_rect_sketch(
        leg_body, "TopBridleSlotProfile", "XZ_Plane",
        "Parameters.TopStretcherTenonV0",
        "Parameters.TopStretcherU",
        "Parameters.TopStretcherTenonThick",
        "Parameters.LegOuterLen - Parameters.TopStretcherU + 60 mm",
        (31.75, 781.832, 38.1, 132.8),
    )
    bridle_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(0, 0, 1), -15.0))
    bridle_sk.setExpression("AttachmentOffset.Rotation.Angle", "-Parameters.LegSplayAngle")
    add_pocket(leg_body, "TopBridleSlotCut", bridle_sk, through_all=True, reversed_cut=False)

    # 5c. Through-mortise for MidShortStretcher (same leg-aligned (v, u) coordinates)
    mid_mort_sk = make_rect_sketch(
        leg_body, "MidStretcherMortiseProfile", "XZ_Plane",
        "Parameters.MidStretcherTenonV0",
        "Parameters.MidStretcherU",
        "Parameters.MidStretcherTenonThick",
        "Parameters.MidStretcherW",
        (19.05, 488.145, 22.225, 77.7875),
    )
    mid_mort_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(0, 0, 1), -15.0))
    mid_mort_sk.setExpression("AttachmentOffset.Rotation.Angle", "-Parameters.LegSplayAngle")
    add_pocket(leg_body, "MidStretcherMortiseCut", mid_mort_sk, through_all=True, reversed_cut=False)

    # 5d. Half-blind dovetail socket on outer leg face for ShortBottomStretcher
    #     YZ_Plane rotated +LegSplayAngle around local X (+Y_body):
    #     sketch x = +Y_body, sketch y = +u (along leg), sketch normal = +v (into leg!).
    dt_sk = new_sketch(leg_body, "BottomDovetailSocketProfile", "YZ_Plane")
    dt_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(1, 0, 0), 15.0))
    dt_sk.setExpression("AttachmentOffset.Rotation.Angle", "Parameters.LegSplayAngle")
    u_mid_expr = "Parameters.BotStretcherU + Parameters.BotStretcherW / 2"
    u_mid_val = 35.707 + 65.0875 / 2.0
    # Extend 5 mm past Y=LegThickness straight out so the inner face cuts cleanly with no coplanar artifact
    add_constrained_polygon(dt_sk, [
        (25.4, u_mid_val - 29.36875,
         "Parameters.BotStretcherDovetailInset",
         f"{u_mid_expr} - Parameters.BotStretcherTailW / 2"),
        (79.375, u_mid_val - 13.49375,
         "Parameters.LegThickness",
         f"{u_mid_expr} - Parameters.BotStretcherNeckW / 2"),
        (84.375, u_mid_val - 13.49375,
         "Parameters.LegThickness + 5 mm",
         f"{u_mid_expr} - Parameters.BotStretcherNeckW / 2"),
        (84.375, u_mid_val + 13.49375,
         "Parameters.LegThickness + 5 mm",
         f"{u_mid_expr} + Parameters.BotStretcherNeckW / 2"),
        (79.375, u_mid_val + 13.49375,
         "Parameters.LegThickness",
         f"{u_mid_expr} + Parameters.BotStretcherNeckW / 2"),
        (25.4, u_mid_val + 29.36875,
         "Parameters.BotStretcherDovetailInset",
         f"{u_mid_expr} + Parameters.BotStretcherTailW / 2"),
    ])
    # Normal is +v (into leg), so Pocket Reversed=True cuts along +normal = +v into the leg by 25.4 mm!
    add_pocket(leg_body, "BottomDovetailSocketCut", dt_sk, "Parameters.BotStretcherThick", reversed_cut=True)
    set_color(leg_body, (0.68, 0.50, 0.34))

    # Y-mirrored back leg template (Part::Mirroring across XZ plane: Y -> -Y, preserves valid normals & volume)
    leg_mirrored = doc.addObject("Part::Mirroring", "Leg_Mirrored")
    leg_mirrored.Source = leg_body
    leg_mirrored.Normal = App.Vector(0, 1, 0)
    leg_mirrored.Base = App.Vector(0, 0, 0)
    parts_grp.addObject(leg_mirrored)
    set_color(leg_mirrored, (0.68, 0.50, 0.34))

    # -----------------------------------------------------------------------
    # 6. Short Stretchers (Top bridle, Mid flush-outer, Bottom dovetailed)
    # -----------------------------------------------------------------------
    # 6a. ShortTopStretcher_Body (14 faces, aligned with 15-deg leg, top flush at Z=LegHeight)
    short_top_body = doc.addObject("PartDesign::Body", "ShortTopStretcher_Body")
    parts_grp.addObject(short_top_body)

    st_center_sk = new_sketch(short_top_body, "ShortTopCenterProfile", "XZ_Plane")
    st_center_sk.AttachmentOffset = App.Placement(
        App.Vector(0, 0, -vs.LegThickness.Value),
        App.Rotation(App.Vector(0, 0, 1), -15.0),
    )
    st_center_sk.setExpression("AttachmentOffset.Base.z", "-Parameters.LegThickness")
    st_center_sk.setExpression("AttachmentOffset.Rotation.Angle", "-Parameters.LegSplayAngle")
    add_constrained_polygon(st_center_sk, [
        (25.4, 781.832,
         "Parameters.TopStretcherV0",
         "Parameters.TopStretcherU"),
        (76.2, 781.832,
         "Parameters.TopStretcherV0 + Parameters.TopStretcherThick",
         "Parameters.TopStretcherU"),
        (76.2, 875.038,
         "Parameters.TopStretcherV0 + Parameters.TopStretcherThick",
         "Parameters.LegOuterLen + (Parameters.TopStretcherV0 + Parameters.TopStretcherThick) * tan(Parameters.LegSplayAngle)"),
        (25.4, 861.426,
         "Parameters.TopStretcherV0",
         "Parameters.LegOuterLen + Parameters.TopStretcherV0 * tan(Parameters.LegSplayAngle)"),
    ])
    add_pad(
        short_top_body, "ShortTopCenterPad", st_center_sk,
        "MasterEndSkeleton.Constraints.BenchDepth - 2 * Parameters.LegThickness",
        reversed_pad=True,
    )

    st_tenon_sk = new_sketch(short_top_body, "ShortTopTenonProfile", "XZ_Plane")
    st_tenon_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(0, 0, 1), -15.0))
    st_tenon_sk.setExpression("AttachmentOffset.Rotation.Angle", "-Parameters.LegSplayAngle")
    add_constrained_polygon(st_tenon_sk, [
        (31.75, 781.832,
         "Parameters.TopStretcherTenonV0",
         "Parameters.TopStretcherU"),
        (69.85, 781.832,
         "Parameters.TopStretcherTenonV0 + Parameters.TopStretcherTenonThick",
         "Parameters.TopStretcherU"),
        (69.85, 873.337,
         "Parameters.TopStretcherTenonV0 + Parameters.TopStretcherTenonThick",
         "Parameters.LegOuterLen + (Parameters.TopStretcherTenonV0 + Parameters.TopStretcherTenonThick) * tan(Parameters.LegSplayAngle)"),
        (31.75, 863.128,
         "Parameters.TopStretcherTenonV0",
         "Parameters.LegOuterLen + Parameters.TopStretcherTenonV0 * tan(Parameters.LegSplayAngle)"),
    ])
    add_pad(short_top_body, "ShortTopTenonPad", st_tenon_sk, "MasterEndSkeleton.Constraints.BenchDepth", reversed_pad=True)
    set_color(short_top_body, (0.65, 0.47, 0.31))

    # 6b. MidShortStretcher_Body (10 faces, flush with outer 15-deg leg face, through-tenons both ends)
    mid_short_body = doc.addObject("PartDesign::Body", "MidShortStretcher_Body")
    parts_grp.addObject(mid_short_body)

    ms_center_sk = make_rect_sketch(
        mid_short_body, "MidShortCenterProfile", "XZ_Plane",
        "0 mm", "Parameters.MidStretcherU",
        "Parameters.MidStretcherThick", "Parameters.MidStretcherW",
        (0.0, 488.145, 41.275, 77.7875),
    )
    ms_center_sk.AttachmentOffset = App.Placement(
        App.Vector(0, 0, -vs.LegThickness.Value),
        App.Rotation(App.Vector(0, 0, 1), -15.0),
    )
    ms_center_sk.setExpression("AttachmentOffset.Base.z", "-Parameters.LegThickness")
    ms_center_sk.setExpression("AttachmentOffset.Rotation.Angle", "-Parameters.LegSplayAngle")
    add_pad(
        mid_short_body, "MidShortCenterPad", ms_center_sk,
        "MasterEndSkeleton.Constraints.BenchDepth - 2 * Parameters.LegThickness",
        reversed_pad=True,
    )

    ms_tenon_sk = make_rect_sketch(
        mid_short_body, "MidShortTenonProfile", "XZ_Plane",
        "Parameters.MidStretcherTenonV0", "Parameters.MidStretcherU",
        "Parameters.MidStretcherTenonThick", "Parameters.MidStretcherW",
        (19.05, 488.145, 22.225, 77.7875),
    )
    ms_tenon_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(0, 0, 1), -15.0))
    ms_tenon_sk.setExpression("AttachmentOffset.Rotation.Angle", "-Parameters.LegSplayAngle")
    add_pad(mid_short_body, "MidShortTenonPad", ms_tenon_sk, "MasterEndSkeleton.Constraints.BenchDepth", reversed_pad=True)
    set_color(mid_short_body, (0.65, 0.47, 0.31))

    # 6c. ShortBottomStretcher_Body (14 faces, half-blind dovetail rail flush with outer leg face)
    #     Built directly at real Y=[25.4..584.2] on rotated YZ_Plane so Body.Placement is identity
    #     (no offset lost when instanced via App::Link!).
    bot_short_body = doc.addObject("PartDesign::Body", "ShortBottomStretcher_Body")
    parts_grp.addObject(bot_short_body)

    bs_sk = new_sketch(bot_short_body, "ShortBottomProfile", "YZ_Plane")
    bs_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(1, 0, 0), 15.0))
    bs_sk.setExpression("AttachmentOffset.Rotation.Angle", "Parameters.LegSplayAngle")
    bd_expr = "MasterEndSkeleton.Constraints.BenchDepth"
    u_bot_expr = "Parameters.BotStretcherU"
    u_top_expr = "Parameters.BotStretcherU + Parameters.BotStretcherW"
    add_constrained_polygon(bs_sk, [
        # Front dovetail tail bottom -> neck -> rail bottom -> back neck -> back tail
        (25.4, u_mid_val - 29.36875,
         "Parameters.BotStretcherDovetailInset",
         f"{u_mid_expr} - Parameters.BotStretcherTailW / 2"),
        (79.375, u_mid_val - 13.49375,
         "Parameters.LegThickness",
         f"{u_mid_expr} - Parameters.BotStretcherNeckW / 2"),
        (79.375, 35.707,
         "Parameters.LegThickness",
         u_bot_expr),
        (530.225, 35.707,
         f"{bd_expr} - Parameters.LegThickness",
         u_bot_expr),
        (530.225, u_mid_val - 13.49375,
         f"{bd_expr} - Parameters.LegThickness",
         f"{u_mid_expr} - Parameters.BotStretcherNeckW / 2"),
        (584.2, u_mid_val - 29.36875,
         f"{bd_expr} - Parameters.BotStretcherDovetailInset",
         f"{u_mid_expr} - Parameters.BotStretcherTailW / 2"),
        # Back dovetail tail top -> neck -> rail top -> front neck -> front tail top
        (584.2, u_mid_val + 29.36875,
         f"{bd_expr} - Parameters.BotStretcherDovetailInset",
         f"{u_mid_expr} + Parameters.BotStretcherTailW / 2"),
        (530.225, u_mid_val + 13.49375,
         f"{bd_expr} - Parameters.LegThickness",
         f"{u_mid_expr} + Parameters.BotStretcherNeckW / 2"),
        (530.225, 100.7945,
         f"{bd_expr} - Parameters.LegThickness",
         u_top_expr),
        (79.375, 100.7945,
         "Parameters.LegThickness",
         u_top_expr),
        (79.375, u_mid_val + 13.49375,
         "Parameters.LegThickness",
         f"{u_mid_expr} + Parameters.BotStretcherNeckW / 2"),
        (25.4, u_mid_val + 29.36875,
         "Parameters.BotStretcherDovetailInset",
         f"{u_mid_expr} + Parameters.BotStretcherTailW / 2"),
    ])
    # Rotated YZ_Plane normal is +v (into leg), so Pad Reversed=False extrudes +v by 25.4 mm!
    add_pad(bot_short_body, "ShortBottomPad", bs_sk, "Parameters.BotStretcherThick", reversed_pad=False)
    set_color(bot_short_body, (0.65, 0.47, 0.31))

    # -----------------------------------------------------------------------
    # 7. Long Stretchers (FrontStretcher_Body & BackStretcher_Body)
    #    1911.35 mm total length, true 15-deg angled shoulders, angled 15-deg/10.46-deg
    #    tusk-wedge mortises, and Backer bottom-tenon mortise on FrontStretcher.
    # -----------------------------------------------------------------------
    def build_long_stretcher(
        name: str,
        thick_expr: str,
        y_pos_expr: str,
        tenon_y0_expr: str,
        tenon_y0_init: float,
        wedge_y0_expr: str,
        wedge_y0_init: float,
        has_backer_mortise: bool,
    ):
        body = doc.addObject("PartDesign::Body", name)
        span_expr = "MasterSideSkeleton.Constraints.LongShoulderBottomSpan"

        # 7a. Full-length through-tenon beam (1911.35 mm)
        tenon_sk = make_rect_sketch(
            body, f"{name}_TenonProfile", "XZ_Plane",
            "-Parameters.TenonOverhang", "0 mm",
            f"{span_expr} + 2 * Parameters.TenonOverhang",
            "Parameters.LongStretcherH",
            (-247.65, 0.0, 1911.35, 101.6),
        )
        tenon_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, -tenon_y0_init), App.Rotation())
        tenon_sk.setExpression("AttachmentOffset.Base.z", f"-({tenon_y0_expr})")
        add_pad(body, f"{name}_TenonPad", tenon_sk, "Parameters.TenonThick", reversed_pad=True)

        # 7b. Thicker center beam with TRUE 15-deg angled shoulders (trapezoid in XZ)
        center_sk = new_sketch(body, f"{name}_BodyProfile", "XZ_Plane")
        add_constrained_polygon(center_sk, [
            (0.0, 0.0, "0 mm", "0 mm"),
            (1416.050, 0.0, span_expr, "0 mm"),
            (1388.826, 101.6,
             f"{span_expr} - Parameters.LongShoulderShift",
             "Parameters.LongStretcherH"),
            (27.224, 101.6,
             "Parameters.LongShoulderShift",
             "Parameters.LongStretcherH"),
        ])
        add_pad(body, f"{name}_BodyPad", center_sk, thick_expr, reversed_pad=True)

        # 7c. Left & right angled tusk-wedge mortises (extended 5 mm top & bottom along exact slopes)
        #     Inner wall parallel to 15-deg leg outer face (+3/16" drawbore clearance into leg);
        #     Outer wall coplanar with tusk wedge's tapered outer face!
        def add_wedge_mortise(side: str) -> None:
            w_sk = new_sketch(body, f"{name}_{side}WedgeMortise", "XZ_Plane")
            w_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, -wedge_y0_init), App.Rotation())
            w_sk.setExpression("AttachmentOffset.Base.z", f"-({wedge_y0_expr})")
            # Linear extrapolation by +-5 mm along Z so the pocket exits top & bottom cleanly
            ext = 5.0
            if side == "Left":
                in_b = "-MasterSideSkeleton.Constraints.LegFootX + Parameters.WedgeDrawClearance"
                in_t = f"{in_b} + Parameters.LongShoulderShift"
                out_b = "-Parameters.WedgeMortiseBotDist"
                out_t = "-Parameters.WedgeMortiseTopDist"
                pts = [
                    (-145.5, -ext,
                     f"{out_b} - ({out_t} - ({out_b})) * ({ext} mm / Parameters.LongStretcherH)",
                     f"-{ext} mm"),
                    (-101.8, -ext,
                     f"{in_b} - ({in_t} - ({in_b})) * ({ext} mm / Parameters.LongStretcherH)",
                     f"-{ext} mm"),
                    (-71.8, 101.6 + ext,
                     f"{in_t} + ({in_t} - ({in_b})) * ({ext} mm / Parameters.LongStretcherH)",
                     f"Parameters.LongStretcherH + {ext} mm"),
                    (-124.9, 101.6 + ext,
                     f"{out_t} + ({out_t} - ({out_b})) * ({ext} mm / Parameters.LongStretcherH)",
                     f"Parameters.LongStretcherH + {ext} mm"),
                ]
            else:
                in_b = f"{span_expr} + MasterSideSkeleton.Constraints.LegFootX - Parameters.WedgeDrawClearance"
                in_t = f"{in_b} - Parameters.LongShoulderShift"
                out_b = f"{span_expr} + Parameters.WedgeMortiseBotDist"
                out_t = f"{span_expr} + Parameters.WedgeMortiseTopDist"
                pts = [
                    (1517.8, -ext,
                     f"{in_b} - ({in_t} - ({in_b})) * ({ext} mm / Parameters.LongStretcherH)",
                     f"-{ext} mm"),
                    (1561.5, -ext,
                     f"{out_b} - ({out_t} - ({out_b})) * ({ext} mm / Parameters.LongStretcherH)",
                     f"-{ext} mm"),
                    (1540.9, 101.6 + ext,
                     f"{out_t} + ({out_t} - ({out_b})) * ({ext} mm / Parameters.LongStretcherH)",
                     f"Parameters.LongStretcherH + {ext} mm"),
                    (1487.9, 101.6 + ext,
                     f"{in_t} + ({in_t} - ({in_b})) * ({ext} mm / Parameters.LongStretcherH)",
                     f"Parameters.LongStretcherH + {ext} mm"),
                ]
            add_constrained_polygon(w_sk, pts)
            add_pocket(body, f"{name}_{side}WedgeCut", w_sk, "Parameters.WedgeThick", reversed_cut=False)

        add_wedge_mortise("Left")
        add_wedge_mortise("Right")

        # 7d. FrontStretcher top mortise for Backer's bottom tenons
        if has_backer_mortise:
            bm_sk = make_rect_sketch(
                body, f"{name}_BackerMortiseProfile", "XY_Plane",
                "Parameters.ViseX + 6.35 mm - MasterSideSkeleton.Constraints.LongShoulderBottomX0",
                "Parameters.BackerTenonY0",
                "Parameters.ViseChopW - 6.35 mm",
                "Parameters.BackerTenonThick",
                (94.274, 25.4, 196.85, 19.05),
            )
            bm_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, vs.LongStretcherH.Value), App.Rotation())
            bm_sk.setExpression("AttachmentOffset.Base.z", "Parameters.LongStretcherH")
            add_pocket(body, f"{name}_BackerMortiseCut", bm_sk, "Parameters.BackerMortiseDepth", reversed_cut=False)

        body.Placement = App.Placement(
            App.Vector(vs.LongStretcherX0.Value, 0.0, vs.LongStretcherZ.Value),
            App.Rotation(),
        )
        body.setExpression("Placement.Base.x", "MasterSideSkeleton.Constraints.LongShoulderBottomX0")
        body.setExpression("Placement.Base.y", y_pos_expr)
        body.setExpression("Placement.Base.z", "Parameters.LongStretcherZ")
        set_color(body, (0.70, 0.52, 0.35))
        return body

    front_stretcher = build_long_stretcher(
        "FrontStretcher_Body",
        "Parameters.FrontStretcherThick",
        "0 mm",
        "Parameters.TenonFrontOffset",
        vs.TenonFrontOffset.Value,
        "Parameters.TenonFrontOffset + Parameters.WedgeThick",
        vs.TenonFrontOffset.Value + vs.WedgeThick.Value,
        has_backer_mortise=True,
    )
    back_stretcher = build_long_stretcher(
        "BackStretcher_Body",
        "Parameters.BackStretcherThick",
        "MasterEndSkeleton.Constraints.BenchDepth - Parameters.BackStretcherThick",
        "Parameters.BackStretcherThick - Parameters.TenonFrontOffset - Parameters.TenonThick",
        vs.BackStretcherThick.Value - vs.TenonFrontOffset.Value - vs.TenonThick.Value,
        "Parameters.BackStretcherThick - Parameters.TenonFrontOffset - 2 * Parameters.WedgeThick",
        vs.BackStretcherThick.Value - vs.TenonFrontOffset.Value - 2.0 * vs.WedgeThick.Value,
        has_backer_mortise=False,
    )

    # -----------------------------------------------------------------------
    # 8. TuskWedge_Body (fully constrained profile with rounded outer corners)
    #    Local XZ: straight inner face at X=0 from Z=0 down to Z=-WedgeLength,
    #    wedge extends into -X, padded +Y by WedgeThick (9.525 mm).
    # -----------------------------------------------------------------------
    wedge_body = doc.addObject("PartDesign::Body", "TuskWedge_Body")
    parts_grp.addObject(wedge_body)

    w_sk = new_sketch(wedge_body, "TuskWedgeProfile", "XZ_Plane")
    # Straight inner edge (0,0) -> (0,-222.25)
    w_in = w_sk.addGeometry(Part.LineSegment(App.Vector(0, 0, 0), App.Vector(0, -222.25, 0)), False)
    # Bottom flat edge (0,-222.25) -> (-25.65,-222.25)
    w_bot = w_sk.addGeometry(Part.LineSegment(App.Vector(0, -222.25, 0), App.Vector(-25.65, -222.25, 0)), False)
    # Bottom-outer tangent fillet arc (center ~ (-25.65, -212.21), R = 10.04)
    w_barc = w_sk.addGeometry(
        Part.ArcOfCircle(
            Part.Circle(App.Vector(-25.65, -212.21, 0), App.Vector(0, 0, 1), 10.04),
            math.radians(175.46),
            math.radians(270.0),
        ),
        False,
    )
    # Tapered outer edge (-35.66,-213.00) -> (-50.8,-22.225)
    w_tap = w_sk.addGeometry(Part.LineSegment(App.Vector(-35.66, -213.00, 0), App.Vector(-50.8, -22.225, 0)), False)
    # Head vertical flat (-50.8,-22.225) -> (-50.8,-11.1125)
    w_head = w_sk.addGeometry(Part.LineSegment(App.Vector(-50.8, -22.225, 0), App.Vector(-50.8, -11.1125, 0)), False)
    # Top-outer tangent fillet arc (center (-39.6875, -11.1125), R = 11.1125)
    w_tarc = w_sk.addGeometry(
        Part.ArcOfCircle(
            Part.Circle(App.Vector(-39.6875, -11.1125, 0), App.Vector(0, 0, 1), 11.1125),
            math.radians(90.0),
            math.radians(180.0),
        ),
        False,
    )
    # Top flat edge (-39.6875, 0) -> (0, 0)
    w_top = w_sk.addGeometry(Part.LineSegment(App.Vector(-39.6875, 0, 0), App.Vector(0, 0, 0)), False)
    # Construction line locking exact taper slope from (-50.8, -22.225) to sharp tip (-34.925, -222.25)
    w_ref = w_sk.addGeometry(Part.LineSegment(App.Vector(-50.8, -22.225, 0), App.Vector(-34.925, -222.25, 0)), True)

    w_sk.addConstraint([
        Sketcher.Constraint("Coincident", w_in, 1, -1, 1),
        Sketcher.Constraint("Vertical", w_in),
        Sketcher.Constraint("Coincident", w_in, 2, w_bot, 1),
        Sketcher.Constraint("Horizontal", w_bot),
        # Bottom fillet tangent to bottom flat and tapered edge (Arc end 2 is at 270 deg = bottom, start 1 at 175.46 deg = taper)
        Sketcher.Constraint("Tangent", w_bot, 2, w_barc, 2),
        Sketcher.Constraint("Tangent", w_barc, 1, w_tap, 1),
        Sketcher.Constraint("Coincident", w_tap, 2, w_head, 1),
        Sketcher.Constraint("Vertical", w_head),
        # Top fillet tangent to head flat (arc end 2 = 180 deg) and top flat (arc start 1 = 90 deg)
        Sketcher.Constraint("Tangent", w_head, 2, w_tarc, 2),
        Sketcher.Constraint("Tangent", w_tarc, 1, w_top, 1),
        Sketcher.Constraint("Horizontal", w_top),
        Sketcher.Constraint("Coincident", w_top, 2, w_in, 1),
        # Taper line collinear with exact sharp-tip construction line
        Sketcher.Constraint("Coincident", w_ref, 1, w_tap, 2),
        Sketcher.Constraint("PointOnObject", w_tap, 1, w_ref),
    ])
    c_wl = w_sk.addConstraint(Sketcher.Constraint("DistanceY", w_in, 2, w_in, 1, 222.25))
    c_ww = w_sk.addConstraint(Sketcher.Constraint("DistanceX", w_head, 1, -1, 1, 50.8))
    c_whf = w_sk.addConstraint(Sketcher.Constraint("DistanceY", w_head, 1, -1, 1, 22.225))
    c_wsx = w_sk.addConstraint(Sketcher.Constraint("DistanceX", w_ref, 2, -1, 1, 34.925))
    c_wsy = w_sk.addConstraint(Sketcher.Constraint("DistanceY", w_ref, 2, -1, 1, 222.25))
    c_wtr = w_sk.addConstraint(Sketcher.Constraint("Radius", w_tarc, 11.1125))
    c_wbr = w_sk.addConstraint(Sketcher.Constraint("Radius", w_barc, 10.04))
    w_sk.setExpression(f"Constraints[{c_wl}]", "Parameters.WedgeLength")
    w_sk.setExpression(f"Constraints[{c_ww}]", "Parameters.WedgeTopW")
    w_sk.setExpression(f"Constraints[{c_whf}]", "Parameters.WedgeHeadFlat")
    w_sk.setExpression(f"Constraints[{c_wsx}]", "Parameters.WedgeSharpTipW")
    w_sk.setExpression(f"Constraints[{c_wsy}]", "Parameters.WedgeLength")
    w_sk.setExpression(f"Constraints[{c_wtr}]", "Parameters.WedgeTopFilletR")
    w_sk.setExpression(f"Constraints[{c_wbr}]", "Parameters.WedgeBotFilletR")

    add_pad(wedge_body, "TuskWedgePad", w_sk, "Parameters.WedgeThick", reversed_pad=True)
    set_color(wedge_body, (0.52, 0.32, 0.18))

    # -----------------------------------------------------------------------
    # 9. Backer_Body (angled left edge flush against Leg_FL, top tenon into Top,
    #    split bottom tenons into FrontStretcher, parallel-guide slot, screw bore)
    # -----------------------------------------------------------------------
    backer_body = doc.addObject("PartDesign::Body", "Backer_Body")
    str_top_expr = "(Parameters.LongStretcherZ + Parameters.LongStretcherH)"

    # 9a. Main Backer body (5-sided polygon in XZ, X_local=0 at BackerLeftX, Z_local=0 at top of FrontStretcher)
    bk_main_sk = new_sketch(backer_body, "BackerProfile", "XZ_Plane")
    add_constrained_polygon(bk_main_sk, [
        (0.0, 0.0, "0 mm", "0 mm"),
        (222.25, 0.0, "Parameters.BackerWidth", "0 mm"),
        (222.25, 539.531,
         "Parameters.BackerWidth",
         f"MasterSideSkeleton.Constraints.LegHeight - {str_top_expr}"),
        (90.217, 539.531,
         "MasterSideSkeleton.Constraints.LeftLegInnerTopX - Parameters.BackerLeftX",
         f"MasterSideSkeleton.Constraints.LegHeight - {str_top_expr}"),
        (0.0, 202.836,
         "0 mm",
         f"Parameters.BackerLeftKneeZ - {str_top_expr}"),
    ])
    add_pad(backer_body, "BackerMainPad", bk_main_sk, "Parameters.FrontStretcherThick", reversed_pad=True)

    # 9b. Top tenon (seating inside Top_Body's underside mortise)
    bk_top_sk = new_sketch(backer_body, "BackerTopTenonProfile", "XZ_Plane")
    bk_top_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, -vs.BackerTenonY0.Value), App.Rotation())
    bk_top_sk.setExpression("AttachmentOffset.Base.z", "-Parameters.BackerTenonY0")
    bk_h_expr = f"(MasterSideSkeleton.Constraints.LegHeight - {str_top_expr})"
    add_constrained_polygon(bk_top_sk, [
        (90.217, 539.531,
         "MasterSideSkeleton.Constraints.LeftLegInnerTopX - Parameters.BackerLeftX",
         bk_h_expr),
        (209.550, 539.531,
         "Parameters.ViseX + Parameters.ViseChopW - Parameters.BackerLeftX",
         bk_h_expr),
        (209.550, 558.101,
         "Parameters.ViseX + Parameters.ViseChopW - Parameters.BackerLeftX",
         f"{bk_h_expr} + Parameters.BackerTopTenonH"),
        (97.896, 558.101,
         "MasterSideSkeleton.Constraints.LeftLegInnerTopX - Parameters.BackerLeftX + 7.679 mm",
         f"{bk_h_expr} + Parameters.BackerTopTenonH"),
    ])
    add_pad(backer_body, "BackerTopTenonPad", bk_top_sk, "Parameters.BackerTenonThick", reversed_pad=True)

    # 9c. Split bottom tenons (seating inside FrontStretcher's top mortise, straddling the guide slot)
    bk_bot_l_sk = make_rect_sketch(
        backer_body, "BackerBotTenonLeftProfile", "XZ_Plane",
        "12.7 mm", "-Parameters.BackerBotTenonH",
        "Parameters.ViseX + Parameters.ViseChopW / 2 - Parameters.ViseGuideW / 2 - Parameters.BackerLeftX - 12.7 mm",
        "Parameters.BackerBotTenonH",
        (12.7, -19.05, 82.55, 19.05),
    )
    bk_bot_l_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, -vs.BackerTenonY0.Value), App.Rotation())
    bk_bot_l_sk.setExpression("AttachmentOffset.Base.z", "-Parameters.BackerTenonY0")
    add_pad(backer_body, "BackerBotTenonLeftPad", bk_bot_l_sk, "Parameters.BackerTenonThick", reversed_pad=True)

    bk_bot_r_sk = make_rect_sketch(
        backer_body, "BackerBotTenonRightProfile", "XZ_Plane",
        "Parameters.ViseX + Parameters.ViseChopW / 2 + Parameters.ViseGuideW / 2 - Parameters.BackerLeftX",
        "-Parameters.BackerBotTenonH",
        "Parameters.ViseChopW / 2 - Parameters.ViseGuideW / 2",
        "Parameters.BackerBotTenonH",
        (120.65, -19.05, 88.9, 19.05),
    )
    bk_bot_r_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, -vs.BackerTenonY0.Value), App.Rotation())
    bk_bot_r_sk.setExpression("AttachmentOffset.Base.z", "-Parameters.BackerTenonY0")
    add_pad(backer_body, "BackerBotTenonRightPad", bk_bot_r_sk, "Parameters.BackerTenonThick", reversed_pad=True)

    # 9d. Parallel-guide through-slot (1" x 2" at bottom center of Backer)
    bk_slot_sk = make_rect_sketch(
        backer_body, "BackerGuideSlotProfile", "XZ_Plane",
        "Parameters.ViseX + Parameters.ViseChopW / 2 - Parameters.ViseGuideW / 2 - Parameters.BackerLeftX",
        "-2 mm",
        "Parameters.ViseGuideW",
        "Parameters.ViseGuideH + 2 mm",
        (95.25, -2.0, 25.4, 52.8),
    )
    add_pocket(backer_body, "BackerGuideSlotCut", bk_slot_sk, through_all=True, reversed_cut=False)

    # 9e. Vise screw through-bore (2.25" diameter)
    bk_bore_sk = new_sketch(backer_body, "BackerScrewBoreProfile", "XZ_Plane")
    bk_bc = bk_bore_sk.addGeometry(
        Part.Circle(App.Vector(107.95, 399.831, 0), App.Vector(0, 0, 1), 28.575),
        False,
    )
    c_bx = bk_bore_sk.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, bk_bc, 3, 107.95))
    c_bz = bk_bore_sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, bk_bc, 3, 399.831))
    c_br = bk_bore_sk.addConstraint(Sketcher.Constraint("Radius", bk_bc, 28.575))
    bk_bore_sk.setExpression(f"Constraints[{c_bx}]", "Parameters.ViseX + Parameters.ViseChopW / 2 - Parameters.BackerLeftX")
    bk_bore_sk.setExpression(f"Constraints[{c_bz}]", f"Parameters.ViseScrewZ - {str_top_expr}")
    bk_bore_sk.setExpression(f"Constraints[{c_br}]", "Parameters.ViseScrewDia / 2")
    add_pocket(backer_body, "BackerScrewBoreCut", bk_bore_sk, through_all=True, reversed_cut=False)

    backer_body.Placement = App.Placement(
        App.Vector(vs.BackerLeftX.Value, 0.0, vs.LongStretcherZ.Value + vs.LongStretcherH.Value),
        App.Rotation(),
    )
    backer_body.setExpression("Placement.Base.x", "Parameters.BackerLeftX")
    backer_body.setExpression("Placement.Base.z", str_top_expr)
    set_color(backer_body, (0.68, 0.50, 0.34))

    # -----------------------------------------------------------------------
    # 10. Leg Vise parts (ViseChop_Body, ViseScrew_Body, ViseHandle_Body)
    #     Every sketch 100% fully constrained and parametric!
    # -----------------------------------------------------------------------
    # 10a. ViseChop_Body (bottom tapers, top front bevel + side corner bevels, screw bore, guide bar)
    chop_body = doc.addObject("PartDesign::Body", "ViseChop_Body")
    parts_grp.addObject(chop_body)

    ch_sk = new_sketch(chop_body, "ChopProfile", "XZ_Plane")
    add_constrained_polygon(ch_sk, [
        (25.4, 0.0, "Parameters.ViseChopBotTaper", "0 mm"),
        (177.8, 0.0, "Parameters.ViseChopW - Parameters.ViseChopBotTaper", "0 mm"),
        (203.2, 165.1, "Parameters.ViseChopW", "Parameters.ViseChopBotTaperH"),
        (203.2, 730.031, "Parameters.ViseChopW", "Parameters.ViseChopH"),
        (0.0, 730.031, "0 mm", "Parameters.ViseChopH"),
        (0.0, 165.1, "0 mm", "Parameters.ViseChopBotTaperH"),
    ])
    add_pad(chop_body, "ChopPad", ch_sk, "Parameters.ViseChopThick", reversed_pad=True)

    # Top front bevel (YZ_Plane: Y=[0..31.75] at Z=ViseChopH, down to Y=0 at Z=ViseChopH-41.048)
    ch_bev_sk = new_sketch(chop_body, "ChopFrontBevelProfile", "YZ_Plane")
    add_constrained_polygon(ch_bev_sk, [
        (-1.0, 731.031, "-1 mm", "Parameters.ViseChopH + 1 mm"),
        (31.75, 731.031, "Parameters.ViseChopThick - Parameters.ViseChopTopThick", "Parameters.ViseChopH + 1 mm"),
        (31.75, 730.031, "Parameters.ViseChopThick - Parameters.ViseChopTopThick", "Parameters.ViseChopH"),
        (0.0, 688.983, "0 mm", "Parameters.ViseChopH - Parameters.ViseChopTopBevelH"),
        (-1.0, 688.983, "-1 mm", "Parameters.ViseChopH - Parameters.ViseChopTopBevelH"),
    ])
    # YZ_Plane normal is +X, so Pocket Reversed=True cuts +X through full Chop width!
    add_pocket(chop_body, "ChopFrontBevelCut", ch_bev_sk, through_all=True, reversed_cut=True)

    # Upper-front left & right corner bevel facets (matching SKP Faces 15 & 17 via SubtractiveLoft?
    # Even simpler & cleaner: DatumPlane through the 3 corner points is exact, OR a single YZ_Plane
    # pocket? No, the side facets slope in X, Y, and Z — let's use a PartDesign::Plane positioned
    # at each upper corner and pocket outward along its normal!)
    # Check exact facet plane normal for left corner:
    #   P0 = (0, 0, H - 165.1), P1 = (0, 31.75, H), P2 = (19.085, 0, H - 41.048)
    #   (P1 - P0) = (0, 31.75, 165.1), (P2 - P0) = (19.085, 0, 124.052)
    #   n_out = (P2 - P0) x (P1 - P0) = (-3938.65, -3150.93, 605.95) -> normalized (-0.7753, -0.6202, 0.1193)
    #   That matches SKP Face 15 n=(-0.7753, -0.6202, 0.1193) EXACTLY!
    def add_chop_corner_bevel(side: str) -> None:
        dp = chop_body.newObject("PartDesign::Plane", f"Chop{side}BevelPlane")
        dp.AttachmentSupport = [(_body_plane(chop_body, "XY_Plane"), "")]
        dp.MapMode = "FlatFace"
        # Compute exact outward normal rotation from +Z to n_out
        n_vec = App.Vector(-0.7753 if side == "Left" else 0.7753, -0.6202, 0.1193)
        n_vec.normalize()
        rot = App.Rotation(App.Vector(0, 0, 1), n_vec)
        x_base = 0.0 if side == "Left" else vs.ViseChopW.Value
        dp.AttachmentOffset = App.Placement(
            App.Vector(x_base, vs.ViseChopThick.Value - vs.ViseChopTopThick.Value, vs.ViseChopH.Value),
            rot,
        )
        if side == "Right":
            dp.setExpression("AttachmentOffset.Base.x", "Parameters.ViseChopW")
        dp.setExpression("AttachmentOffset.Base.y", "Parameters.ViseChopThick - Parameters.ViseChopTopThick")
        dp.setExpression("AttachmentOffset.Base.z", "Parameters.ViseChopH")
        dp.Visibility = False

        c_sk = chop_body.newObject("Sketcher::SketchObject", f"Chop{side}BevelProfile")
        c_sk.AttachmentSupport = [(dp, "")]
        c_sk.MapMode = "FlatFace"
        g0 = c_sk.addGeometry(Part.LineSegment(App.Vector(-250, -250, 0), App.Vector(250, -250, 0)), False)
        g1 = c_sk.addGeometry(Part.LineSegment(App.Vector(250, -250, 0), App.Vector(250, 250, 0)), False)
        g2 = c_sk.addGeometry(Part.LineSegment(App.Vector(250, 250, 0), App.Vector(-250, 250, 0)), False)
        g3 = c_sk.addGeometry(Part.LineSegment(App.Vector(-250, 250, 0), App.Vector(-250, -250, 0)), False)
        c_sk.addConstraint([
            Sketcher.Constraint("Coincident", g0, 2, g1, 1),
            Sketcher.Constraint("Coincident", g1, 2, g2, 1),
            Sketcher.Constraint("Coincident", g2, 2, g3, 1),
            Sketcher.Constraint("Coincident", g3, 2, g0, 1),
            Sketcher.Constraint("Horizontal", g0),
            Sketcher.Constraint("Horizontal", g2),
            Sketcher.Constraint("Vertical", g1),
            Sketcher.Constraint("Vertical", g3),
            Sketcher.Constraint("DistanceX", -1, 1, g0, 1, -250.0),
            Sketcher.Constraint("DistanceY", -1, 1, g0, 1, -250.0),
            Sketcher.Constraint("DistanceX", g0, 1, g0, 2, 500.0),
            Sketcher.Constraint("DistanceY", g1, 1, g1, 2, 500.0),
        ])
        # Cut in +normal (outward corner side) -> Reversed=True!
        add_pocket(chop_body, f"Chop{side}BevelCut", c_sk, through_all=True, reversed_cut=True)

    add_chop_corner_bevel("Left")
    add_chop_corner_bevel("Right")

    # Vise screw clearance bore through Chop (eliminates Chop-Screw intersection!)
    ch_bore_sk = new_sketch(chop_body, "ChopScrewBoreProfile", "XZ_Plane")
    ch_bc = ch_bore_sk.addGeometry(Part.Circle(App.Vector(101.6, 501.431, 0), App.Vector(0, 0, 1), 28.575), False)
    c_cx = ch_bore_sk.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, ch_bc, 3, 101.6))
    c_cz = ch_bore_sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, ch_bc, 3, 501.431))
    c_cr = ch_bore_sk.addConstraint(Sketcher.Constraint("Radius", ch_bc, 28.575))
    ch_bore_sk.setExpression(f"Constraints[{c_cx}]", "Parameters.ViseChopW / 2")
    ch_bore_sk.setExpression(f"Constraints[{c_cz}]", "Parameters.ViseScrewZ - Parameters.LongStretcherZ")
    ch_bore_sk.setExpression(f"Constraints[{c_cr}]", "Parameters.ViseScrewDia / 2")
    add_pocket(chop_body, "ChopScrewBoreCut", ch_bore_sk, through_all=True, reversed_cut=False)

    # Parallel guide bar extending +Y from rear face of Chop (Y_local = ViseChopThick),
    # flush on top of FrontStretcher (Z_local = LongStretcherH) and passing cleanly through Backer slot!
    guide_sk = make_rect_sketch(
        chop_body, "GuideBarProfile", "XZ_Plane",
        "Parameters.ViseChopW / 2 - Parameters.ViseGuideW / 2",
        "Parameters.LongStretcherH",
        "Parameters.ViseGuideW",
        "Parameters.ViseGuideH",
        (88.9, 101.6, 25.4, 50.8),
    )
    guide_sk.AttachmentOffset = App.Placement(App.Vector(0, 0, -vs.ViseChopThick.Value), App.Rotation())
    guide_sk.setExpression("AttachmentOffset.Base.z", "-Parameters.ViseChopThick")
    add_pad(chop_body, "GuideBarPad", guide_sk, "Parameters.ViseGuideLen", reversed_pad=True)
    set_color(chop_body, (0.74, 0.58, 0.40))

    # 10b. ViseScrew_Body (2.25" wooden screw shaft w/ 2-TPI threads + 3.75" hex hub + 30-deg handle bore)
    screw_body = doc.addObject("PartDesign::Body", "ViseScrew_Body")
    parts_grp.addObject(screw_body)

    sc_sk = new_sketch(screw_body, "ScrewShaftProfile", "XZ_Plane")
    sc_c = sc_sk.addGeometry(Part.Circle(App.Vector(0, 0, 0), App.Vector(0, 0, 1), 28.575), False)
    sc_sk.addConstraint(Sketcher.Constraint("Coincident", sc_c, 3, -1, 1))
    c_sr = sc_sk.addConstraint(Sketcher.Constraint("Radius", sc_c, 28.575))
    sc_sk.setExpression(f"Constraints[{c_sr}]", "Parameters.ViseScrewDia / 2")
    add_pad(screw_body, "ScrewShaftPad", sc_sk, "Parameters.ViseScrewShaftLen", reversed_pad=True)

    # 2-TPI (~60-deg truncated wooden V-thread) cut via PartDesign::SubtractiveHelix starting
    # behind the smooth Chop journal (Y = ViseChopThick) and running cleanly off the shaft tail.
    th_sk = new_sketch(screw_body, "ScrewThreadProfile", "XY_Plane")
    r_root_expr = "Parameters.ViseScrewDia / 2 - Parameters.ViseScrewThreadDepth"
    r_out_expr = "Parameters.ViseScrewDia / 2 + 1 mm"
    y_c_expr = "Parameters.ViseChopThick + Parameters.ViseScrewPitch / 2"
    add_constrained_polygon(th_sk, [
        (22.225, 68.85, r_root_expr, f"{y_c_expr} - Parameters.ViseScrewRootFlat / 2"),
        (29.575, 64.75, r_out_expr, f"{y_c_expr} - Parameters.ViseScrewGrooveOuterW / 2"),
        (29.575, 74.95, r_out_expr, f"{y_c_expr} + Parameters.ViseScrewGrooveOuterW / 2"),
        (22.225, 70.85, r_root_expr, f"{y_c_expr} + Parameters.ViseScrewRootFlat / 2"),
    ])
    th_sk.Visibility = False
    hlx = screw_body.newObject("PartDesign::SubtractiveHelix", "ScrewThreadCut")
    hlx.Profile = th_sk
    hlx.ReferenceAxis = (screw_body.Origin.OriginFeatures[1], [""])  # Y_Axis
    hlx.Mode = 0  # Pitch-Height-Angle
    hlx.LeftHanded = False
    hlx.Reversed = False
    hlx.setExpression("Pitch", "Parameters.ViseScrewPitch")
    hlx.setExpression("Height", "Parameters.ViseScrewShaftLen - Parameters.ViseChopThick + Parameters.ViseScrewPitch")

    hub_sk = make_regular_polygon_sketch(
        screw_body, "ScrewHubProfile", "XZ_Plane",
        sides=6,
        radius_init=47.625,
        radius_expr="Parameters.ViseHubAcrossCorners / 2",
        phase_deg=30.0,       # vertices at 30, 90, 150, 210, 270, 330 -> edges 2 & 5 are Vertical!
        orient_edge_idx=2,
        orient_type="Vertical",
    )
    add_pad(screw_body, "ScrewHubPad", hub_sk, "Parameters.ViseHubLen", reversed_pad=False)

    # Through-bore for the 30-deg handle bar centered at Y = -ViseHubLen / 2
    hb_sk = new_sketch(screw_body, "ScrewHandleBoreProfile", "XY_Plane")
    hb_sk.AttachmentOffset = App.Placement(
        App.Vector(0, -vs.ViseHubLen.Value / 2.0, 0),
        App.Rotation(App.Vector(0, 1, 0), -30.0),
    )
    hb_sk.setExpression("AttachmentOffset.Base.y", "-Parameters.ViseHubLen / 2")
    hb_sk.setExpression("AttachmentOffset.Rotation.Angle", "-Parameters.ViseHandleAngle")
    hb_c = hb_sk.addGeometry(Part.Circle(App.Vector(0, 0, 0), App.Vector(0, 0, 1), 17.5), False)
    hb_sk.addConstraint(Sketcher.Constraint("Coincident", hb_c, 3, -1, 1))
    c_hbr = hb_sk.addConstraint(Sketcher.Constraint("Radius", hb_c, 17.5))
    hb_sk.setExpression(f"Constraints[{c_hbr}]", "Parameters.ViseHandleHubBoreDia / 2")
    add_pocket(screw_body, "ScrewHandleBoreCut", hb_sk, through_all=True, symmetric=True)
    set_color(screw_body, (0.56, 0.40, 0.25))

    # 10c. ViseHandle_Body (octagonal wooden handle bar + upper end stop pin)
    handle_body = doc.addObject("PartDesign::Body", "ViseHandle_Body")
    parts_grp.addObject(handle_body)

    hd_sk = make_regular_polygon_sketch(
        handle_body, "HandleProfile", "XY_Plane",
        sides=8,
        radius_init=17.4625,
        radius_expr="Parameters.ViseHandleDia / 2",
        phase_deg=22.5,
        orient_edge_idx=1,
        orient_type="Horizontal",
    )
    hd_sk.AttachmentOffset = App.Placement(
        App.Vector(0, 0, -(vs.ViseHandleLen.Value - vs.ViseHandleTopExt.Value)),
        App.Rotation(),
    )
    hd_sk.setExpression("AttachmentOffset.Base.z", "-(Parameters.ViseHandleLen - Parameters.ViseHandleTopExt)")
    add_pad(handle_body, "HandlePad", hd_sk, "Parameters.ViseHandleLen", reversed_pad=False)
    set_color(handle_body, (0.62, 0.44, 0.28))

    # Hide template bodies and construction skeletons so opening the .FCStd shows the clean bench
    for tmpl in (
        sk_side, sk_end,
        leg_body, leg_mirrored,
        short_top_body, mid_short_body, bot_short_body,
        wedge_body,
        chop_body, screw_body, handle_body,
    ):
        tmpl.Visibility = False

    # -----------------------------------------------------------------------
    # 11. FreeCAD 1.1 Assembly: LegAssembly_Left + 180-deg App::Link Right
    # -----------------------------------------------------------------------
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
        leg_asm_left, "Leg_BL", leg_mirrored,
        App.Placement(App.Vector(0, vs.BenchDepth.Value, 0), App.Rotation()),
        (0.68, 0.50, 0.34),
    )
    leg_bl.setExpression("Placement.Base.y", "MasterEndSkeleton.Constraints.BenchDepth")

    add_link(leg_asm_left, "ShortTopStretcher_L", short_top_body, App.Placement(), (0.65, 0.47, 0.31))
    add_link(leg_asm_left, "MidShortStretcher_L", mid_short_body, App.Placement(), (0.65, 0.47, 0.31))
    add_link(leg_asm_left, "ShortBottomStretcher_L", bot_short_body, App.Placement(), (0.65, 0.47, 0.31))

    g_leg = leg_joints.newObject("App::FeaturePython", "Ground_Leg_FL")
    JointObject.GroundedJoint(g_leg, leg_fl)

    leg_asm_left.Placement = App.Placement(App.Vector(vs.LeftOverhang.Value, 0, 0), App.Rotation())
    leg_asm_left.setExpression("Placement.Base.x", "Parameters.LeftOverhang")

    # Right trestle: App::Link to LegAssembly_Left rotated 180 deg around Z.
    # Because LegAssembly_Left is symmetric in Y (Leg_BL is the Y-mirror of Leg_FL and all 3
    # short stretchers are Y-symmetric), rotating 180 deg around Z reproduces the exact X-mirrored
    # right trestle with front/back mortises and dovetails properly oriented!
    leg_asm_right = doc.addObject("App::Link", "LegAssembly_Right")
    leg_asm_right.LinkedObject = leg_asm_left
    leg_asm_right.Placement = App.Placement(
        App.Vector(vs.LeftOverhang.Value + vs.TrestleSpanBottom.Value, vs.BenchDepth.Value, 0),
        App.Rotation(App.Vector(0, 0, 1), 180),
    )
    leg_asm_right.setExpression("Placement.Base.x", "Parameters.LeftOverhang + Parameters.TrestleSpanBottom")
    leg_asm_right.setExpression("Placement.Base.y", "MasterEndSkeleton.Constraints.BenchDepth")

    # -----------------------------------------------------------------------
    # 12. FreeCAD 1.1 Assembly: LegVise (Chop + Screw + Handle)
    # -----------------------------------------------------------------------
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
        (0.56, 0.40, 0.25),
    )
    screw_lnk.setExpression("Placement.Base.x", "Parameters.ViseChopW / 2")
    screw_lnk.setExpression("Placement.Base.z", "Parameters.ViseScrewZ - Parameters.LongStretcherZ")

    handle_lnk = add_link(
        vise_asm, "Handle", handle_body,
        App.Placement(
            App.Vector(
                vs.ViseChopW.Value / 2.0,
                -vs.ViseHubLen.Value / 2.0,
                vs.ViseScrewZ.Value - vs.LongStretcherZ.Value,
            ),
            App.Rotation(App.Vector(0, 1, 0), -vs.ViseHandleAngle.Value),
        ),
        (0.62, 0.44, 0.28),
    )
    handle_lnk.setExpression("Placement.Base.x", "Parameters.ViseChopW / 2")
    handle_lnk.setExpression("Placement.Base.y", "-Parameters.ViseHubLen / 2")
    handle_lnk.setExpression("Placement.Base.z", "Parameters.ViseScrewZ - Parameters.LongStretcherZ")
    handle_lnk.setExpression("Placement.Rotation.Angle", "-Parameters.ViseHandleAngle")

    g_vise = vise_joints.newObject("App::FeaturePython", "Ground_Chop")
    JointObject.GroundedJoint(g_vise, chop_lnk)

    vise_asm.Placement = App.Placement(
        App.Vector(vs.ViseX.Value, -vs.ViseChopThick.Value, vs.LongStretcherZ.Value),
        App.Rotation(),
    )
    vise_asm.setExpression("Placement.Base.x", "Parameters.ViseX")
    vise_asm.setExpression("Placement.Base.y", "-Parameters.ViseChopThick")
    vise_asm.setExpression("Placement.Base.z", "Parameters.LongStretcherZ")

    # -----------------------------------------------------------------------
    # 13. 4x TuskWedge instances (App::Link) seated cleanly at +-LegSplayAngle
    # -----------------------------------------------------------------------
    wedges_grp = doc.addObject("App::DocumentObjectGroup", "TuskWedges")

    # Left wedges: tilt +LegSplayAngle around +Y -> straight inner face aligns with left leg outer face
    for w_name, wy_expr in (
        ("TuskWedge_FL", "Parameters.TenonFrontOffset + Parameters.WedgeThick"),
        ("TuskWedge_BL", "MasterEndSkeleton.Constraints.BenchDepth - Parameters.TenonFrontOffset - 2 * Parameters.WedgeThick"),
    ):
        wl = doc.addObject("App::Link", w_name)
        wl.LinkedObject = wedge_body
        wl.Placement = App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(0, 1, 0), 15.0))
        wl.setExpression("Placement.Base.x", "Parameters.WedgeLeftTopX")
        wl.setExpression("Placement.Base.y", wy_expr)
        wl.setExpression("Placement.Base.z", "Parameters.WedgeTopZ")
        wl.setExpression("Placement.Rotation.Angle", "Parameters.LegSplayAngle")
        set_color(wl, (0.52, 0.32, 0.18))
        wedges_grp.addObject(wl)

    # Right wedges: 180-deg Z rotation + (-LegSplayAngle) around world Y -> exact X-mirror!
    # Using yaw=180 deg, pitch=-LegSplayAngle in ZYX Euler (or Rotation(Y,-splay)*Rotation(Z,180)):
    # Note: Rotation(Z, 180) * Rotation(Y, +splay) == Rotation(Y, -splay) * Rotation(Z, 180)!
    # So we use an App::Part wrapper rotated 180 deg around Z? Even simpler: FreeCAD expressions
    # support `rotation(vector(0,1,0), -Parameters.LegSplayAngle) * rotation(vector(0,0,1), 180 deg)`!
    for w_name, wy_expr in (
        ("TuskWedge_FR", "Parameters.TenonFrontOffset + 2 * Parameters.WedgeThick"),
        ("TuskWedge_BR", "MasterEndSkeleton.Constraints.BenchDepth - Parameters.TenonFrontOffset - Parameters.WedgeThick"),
    ):
        wl = doc.addObject("App::Link", w_name)
        wl.LinkedObject = wedge_body
        wl.Placement = App.Placement(
            App.Vector(0, 0, 0),
            App.Rotation(App.Vector(0, 1, 0), -15.0).multiply(App.Rotation(App.Vector(0, 0, 1), 180.0)),
        )
        wl.setExpression("Placement.Base.x", "Parameters.WedgeRightTopX")
        wl.setExpression("Placement.Base.y", wy_expr)
        wl.setExpression("Placement.Base.z", "Parameters.WedgeTopZ")
        wl.setExpression(
            "Placement.Rotation",
            "rotation(vector(0, 1, 0), -Parameters.LegSplayAngle) * rotation(vector(0, 0, 1), 180 deg)",
        )
        set_color(wl, (0.52, 0.32, 0.18))
        wedges_grp.addObject(wl)

    # -----------------------------------------------------------------------
    # 14. Top-level App::Part organizing the Moravian Workbench
    # -----------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# Verification (constraints, states, solids, intersections, parametricity, reopen)
# ---------------------------------------------------------------------------

def _collect_world_solids(doc: App.Document) -> list[tuple[str, Part.Shape]]:
    """Collect every visible assembled part solid in world coordinates."""
    parts: list[tuple[str, Part.Shape]] = []

    # Direct bodies
    for name in ("Top_Body", "ToolTray_Body", "FrontStretcher_Body", "BackStretcher_Body", "Backer_Body"):
        obj = doc.getObject(name)
        parts.append((name, obj.Shape.copy()))

    # Tusk wedges (App::Link -> Shape already carries Link.Placement)
    for name in ("TuskWedge_FL", "TuskWedge_BL", "TuskWedge_FR", "TuskWedge_BR"):
        obj = doc.getObject(name)
        parts.append((name, obj.Shape.copy()))

    # LegAssembly_Left children
    leg_l = doc.getObject("LegAssembly_Left")
    leg_r = doc.getObject("LegAssembly_Right")
    for child in leg_l.Group:
        if child.TypeId == "App::Link":
            sh_l = child.Shape.copy()
            sh_l.transformShape(leg_l.Placement.toMatrix(), True)
            parts.append((f"Left.{child.Name}", sh_l))

            sh_r = child.Shape.copy()
            sh_r.transformShape(leg_r.Placement.toMatrix(), True)
            parts.append((f"Right.{child.Name}", sh_r))

    # LegVise children
    vise = doc.getObject("LegVise")
    for child in vise.Group:
        if child.TypeId == "App::Link":
            sh = child.Shape.copy()
            sh.transformShape(vise.Placement.toMatrix(), True)
            parts.append((f"Vise.{child.Name}", sh))

    return parts


def _check_all_objects(doc: App.Document, tag: str) -> tuple[int, int]:
    errors = []
    solid_count = 0
    sketch_count = 0
    for obj in doc.Objects:
        if hasattr(obj, "State"):
            st = list(obj.State)
            if st != ["Up-to-date"]:
                errors.append(f"{obj.Name}: State={st}")
        if obj.TypeId == "Sketcher::SketchObject":
            sketch_count += 1
            if not obj.FullyConstrained:
                errors.append(f"{obj.Name}: FullyConstrained=False")
        if obj.TypeId == "PartDesign::Body":
            sh = obj.Shape
            if sh.isNull() or not sh.isValid() or len(sh.Solids) != 1:
                errors.append(f"{obj.Name}: invalid body shape (solids={len(sh.Solids) if not sh.isNull() else 0})")
            else:
                solid_count += len(sh.Solids)
    if errors:
        for err in errors:
            print(f"VERIFY ERROR [{tag}]:", err)
        raise RuntimeError(f"Model verification [{tag}] failed: " + "; ".join(errors))
    return solid_count, sketch_count


def _check_intersections(doc: App.Document, tol_mm3: float = 1.0) -> None:
    """Verify zero unintended solid-solid intersections between every pair of assembled parts."""
    parts = _collect_world_solids(doc)
    collisions = []
    for i in range(len(parts)):
        n1, s1 = parts[i]
        bb1 = s1.BoundBox
        for j in range(i + 1, len(parts)):
            n2, s2 = parts[j]
            if not bb1.intersect(s2.BoundBox):
                continue
            inter = s1.common(s2)
            vol = inter.Volume
            if vol > tol_mm3:
                collisions.append(f"{n1} <-> {n2}: {vol:.2f} mm^3")
    if collisions:
        for c in collisions:
            print("COLLISION:", c)
        raise RuntimeError(f"Found {len(collisions)} unintended solid-solid collisions: " + "; ".join(collisions))
    print(f"Collision check passed: 0 intersections across {len(parts)} assembled solids ({len(parts)*(len(parts)-1)//2} pairs).")


def verify_model(doc: App.Document) -> None:
    solid_count, sketch_count = _check_all_objects(doc, "nominal")
    print(f"Verified {solid_count} valid PartDesign solids, {sketch_count}/{sketch_count} sketches FullyConstrained, 0 errors/Touched.")

    # Solid-solid collision check at nominal dimensions
    _check_intersections(doc)

    # Parametricity checks across BenchLength, BenchHeight, LegSplayAngle, and ViseChopW
    vs = doc.getObject("Parameters")
    orig = {
        "BenchLength": vs.BenchLength.Value,
        "BenchHeight": vs.BenchHeight.Value,
        "LegSplayAngle": vs.LegSplayAngle.Value,
        "ViseChopW": vs.ViseChopW.Value,
    }

    # Test 1: BenchLength (+300 mm) and BenchHeight (+50 mm)
    vs.BenchLength = orig["BenchLength"] + 300.0
    vs.BenchHeight = orig["BenchHeight"] + 50.0
    doc.recompute()
    _check_all_objects(doc, "len+300_ht+50")
    top_bb = doc.getObject("Top_Body").Shape.BoundBox
    leg_bb = doc.getObject("Leg_Body").Shape.BoundBox
    fs_bb = doc.getObject("FrontStretcher_Body").Shape.BoundBox
    right_asm = doc.getObject("LegAssembly_Right")
    if abs(top_bb.XLength - (orig["BenchLength"] + 300.0)) > 0.1:
        raise RuntimeError(f"Top_Body did not resize: {top_bb.XLength}")
    if abs(leg_bb.ZLength - (orig["BenchHeight"] + 50.0 - vs.TopThickness.Value)) > 0.1:
        raise RuntimeError(f"Leg_Body did not resize in height: {leg_bb.ZLength}")
    if abs(fs_bb.XLength - (1911.35 + 300.0)) > 0.2:
        raise RuntimeError(f"FrontStretcher_Body did not resize: {fs_bb.XLength}")
    expected_right_x = vs.LeftOverhang.Value + (orig["BenchLength"] + 300.0 - vs.LeftOverhang.Value - vs.RightOverhang.Value)
    if abs(right_asm.Placement.Base.x - expected_right_x) > 0.1:
        raise RuntimeError(f"LegAssembly_Right did not follow BenchLength: {right_asm.Placement.Base.x}")
    _check_intersections(doc)

    # Test 2: LegSplayAngle (15 deg -> 12 deg) and ViseChopW (+25.4 mm)
    vs.BenchLength = orig["BenchLength"]
    vs.BenchHeight = orig["BenchHeight"]
    vs.LegSplayAngle = 12.0
    vs.ViseChopW = orig["ViseChopW"] + 25.4
    doc.recompute()
    _check_all_objects(doc, "splay12_chop+1in")
    chop_bb = doc.getObject("ViseChop_Body").Shape.BoundBox
    if abs(chop_bb.XLength - (orig["ViseChopW"] + 25.4)) > 0.1:
        raise RuntimeError(f"ViseChop_Body did not resize: {chop_bb.XLength}")
    leg_bb_12 = doc.getObject("Leg_Body").Shape.BoundBox
    expected_leg_x12 = vs.LegStockWidth.Value / math.cos(math.radians(12.0)) + vs.LegHeight.Value * math.tan(math.radians(12.0))
    if abs(leg_bb_12.XLength - expected_leg_x12) > 0.1:
        raise RuntimeError(f"Leg_Body did not update splay to 12 deg: {leg_bb_12.XLength} vs {expected_leg_x12}")
    _check_intersections(doc)

    print(
        f"Parametricity checks passed: BenchLength {orig['BenchLength']:.1f}->{orig['BenchLength']+300:.1f} mm, "
        f"BenchHeight {orig['BenchHeight']:.1f}->{orig['BenchHeight']+50:.1f} mm, "
        f"LegSplayAngle 15->12 deg, ViseChopW {orig['ViseChopW']:.1f}->{orig['ViseChopW']+25.4:.1f} mm (0 collisions)."
    )

    # Restore nominal dimensions and re-verify cleanly
    for k, v in orig.items():
        setattr(vs, k, v)
    doc.recompute()
    _check_all_objects(doc, "restored")


def verify_reopen(path: Path) -> None:
    """Close and reopen the saved .FCStd, confirming clean recompute and full constraints."""
    doc_name = "MoravianWorkbench"
    if doc_name in App.listDocuments():
        App.closeDocument(doc_name)
    reopened = App.openDocument(str(path))
    recomputed = reopened.recompute()
    if recomputed != 0:
        raise RuntimeError(f"Reopened document required {recomputed} recomputations (expected 0)")
    solid_count, sketch_count = _check_all_objects(reopened, "reopened")
    print(f"Reopen check passed: doc.recompute() == 0, {solid_count} solids, {sketch_count}/{sketch_count} sketches FullyConstrained.")
    return reopened


def setup_gui_view(doc: App.Document) -> None:
    if not App.GuiUp:
        return
    import FreeCADGui as Gui
    from PySide import QtWidgets

    for name in ("MasterSideSkeleton", "MasterEndSkeleton"):
        obj = doc.getObject(name)
        if obj and obj.ViewObject:
            obj.ViewObject.Visibility = False

    view = Gui.activeDocument().activeView()
    if hasattr(view, "setAnimationEnabled"):
        view.setAnimationEnabled(False)
    view.setCameraType("Orthographic")
    view.viewIsometric()
    QtWidgets.QApplication.processEvents()
    view.fitAll()
    QtWidgets.QApplication.processEvents()
    # Ensure orthographic camera sits well outside the model so the near plane never clips
    cam = view.getCameraNode()
    if cam is not None:
        from pivy import coin
        pos = cam.position.getValue()
        ori = cam.orientation.getValue()
        back = ori.multVec(coin.SbVec3f(0.0, 0.0, 1.0))
        cam.position.setValue(pos[0] + back[0] * 4000.0, pos[1] + back[1] * 4000.0, pos[2] + back[2] * 4000.0)
        cam.nearDistance.setValue(10.0)
        cam.farDistance.setValue(20000.0)
        QtWidgets.QApplication.processEvents()


def main() -> None:
    doc = build_model()
    verify_model(doc)
    FCSTD_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.saveAs(str(FCSTD_PATH))
    print(f"Saved {FCSTD_PATH} ({len(doc.Objects)} objects)")
    if App.GuiUp:
        setup_gui_view(doc)
    else:
        verify_reopen(FCSTD_PATH)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Build a parametric FreeCAD 1.1.4 reference model of William's Parametric Garage
(from /Users/Will/Downloads/3D Printing/garagepara.blend and garage.blend).

Run in FreeCAD:
    python3 tools/freecad_probe.py probes/freecad-models/garage-parametric/build.py
    python3 tools/freecad_probe.py --gui probes/freecad-models/garage-parametric/preview.png probes/freecad-models/garage-parametric/build.py
"""
from __future__ import annotations

import math
from pathlib import Path
import sys

import Draft
import FreeCAD as App
import Part
import Sketcher

OUT_DIR = Path(__file__).resolve().parent
FCSTD_PATH = OUT_DIR / "garage-parametric.FCStd"


def _add_var(vs, name: str, prop_type: str, group: str, value: float, doc: str = "") -> None:
    vs.addProperty(prop_type, name, group, doc)
    setattr(vs, name, value)


def _set_expr(obj, prop: str, expr: str) -> None:
    obj.setExpression(prop, expr)


def _add_rect(sketch, x0_expr: str, y0_expr: str, x1_expr: str, y1_expr: str, construction: bool = False) -> list[int]:
    """Add an axis-aligned rectangle with expression-driven bounds."""
    g0 = sketch.addGeometry(Part.LineSegment(App.Vector(0, 0, 0), App.Vector(100, 0, 0)), construction)
    g1 = sketch.addGeometry(Part.LineSegment(App.Vector(100, 0, 0), App.Vector(100, 100, 0)), construction)
    g2 = sketch.addGeometry(Part.LineSegment(App.Vector(100, 100, 0), App.Vector(0, 100, 0)), construction)
    g3 = sketch.addGeometry(Part.LineSegment(App.Vector(0, 100, 0), App.Vector(0, 0, 0)), construction)
    sketch.addConstraint(Sketcher.Constraint("Coincident", g0, 2, g1, 1))
    sketch.addConstraint(Sketcher.Constraint("Coincident", g1, 2, g2, 1))
    sketch.addConstraint(Sketcher.Constraint("Coincident", g2, 2, g3, 1))
    sketch.addConstraint(Sketcher.Constraint("Coincident", g3, 2, g0, 1))
    sketch.addConstraint(Sketcher.Constraint("Horizontal", g0))
    sketch.addConstraint(Sketcher.Constraint("Vertical", g1))
    sketch.addConstraint(Sketcher.Constraint("Horizontal", g2))
    sketch.addConstraint(Sketcher.Constraint("Vertical", g3))

    cx0 = sketch.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, g0, 1, 0.0))
    cy0 = sketch.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, g0, 1, 0.0))
    cx1 = sketch.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, g1, 2, 100.0))
    cy1 = sketch.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, g1, 2, 100.0))
    sketch.setExpression(f"Constraints[{cx0}]", x0_expr)
    sketch.setExpression(f"Constraints[{cy0}]", y0_expr)
    sketch.setExpression(f"Constraints[{cx1}]", x1_expr)
    sketch.setExpression(f"Constraints[{cy1}]", y1_expr)
    return [g0, g1, g2, g3]


def _body_plane(body, role: str):
    """Return the Origin plane feature (e.g. 'XY_Plane', 'XZ_Plane', 'YZ_Plane') of a PartDesign::Body."""
    for feat in body.Origin.OriginFeatures:
        if feat.Role == role:
            return feat
    raise RuntimeError(f"Plane {role!r} not found in {body.Name}.Origin")


def _make_box_body(
    doc,
    name: str,
    x0_expr: str,
    y0_expr: str,
    x1_expr: str,
    y1_expr: str,
    z0_expr: str,
    height_expr: str,
    color: tuple[float, float, float] = (0.76, 0.58, 0.36),
):
    body = doc.addObject("PartDesign::Body", name)
    sk = doc.addObject("Sketcher::SketchObject", f"{name}Sketch")
    body.addObject(sk)
    sk.AttachmentSupport = [(_body_plane(body, "XY_Plane"), "")]
    sk.MapMode = "FlatFace"
    _add_rect(sk, x0_expr, y0_expr, x1_expr, y1_expr)
    _set_expr(sk, "AttachmentOffset.Base.z", z0_expr)

    pad = doc.addObject("PartDesign::Pad", f"{name}Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Type = 0
    _set_expr(pad, "Length", height_expr)

    if getattr(body, "ViewObject", None) is not None:
        body.ViewObject.ShapeColor = color
    return body


def _make_mirror(
    doc,
    name: str,
    source,
    base_x_expr: str = "0",
    base_y_expr: str = "0",
    normal: tuple[float, float, float] = (1.0, 0.0, 0.0),
    color: tuple[float, float, float] | None = None,
):
    mir = doc.addObject("Part::Mirroring", name)
    mir.Source = source
    mir.Normal = App.Vector(*normal)
    mir.Base = App.Vector(0, 0, 0)
    if base_x_expr != "0":
        _set_expr(mir, "Base.x", base_x_expr)
    if base_y_expr != "0":
        _set_expr(mir, "Base.y", base_y_expr)
    if getattr(mir, "ViewObject", None) is not None and color is not None:
        mir.ViewObject.ShapeColor = color
    return mir


def _make_y_array(doc, name: str, source, count: int = 4, step_expr: str = "Parameters.BaySpacing"):
    arr = Draft.make_ortho_array(
        source,
        v_x=App.Vector(100, 0, 0),
        v_y=App.Vector(0, 1750, 0),
        v_z=App.Vector(0, 0, 100),
        n_x=1,
        n_y=count,
        n_z=1,
        use_link=True,
    )
    arr.Label = name
    _set_expr(arr, "IntervalY.y", step_expr)
    return arr


def build_document() -> App.Document:
    doc = App.newDocument("GarageParametric")

    # 1. App::VarSet driving parameters (matches garagepara.blend empties + architectural dims)
    vs = doc.addObject("App::VarSet", "Parameters")
    # 4 primary Blender Empty drivers (in mm; 1 BU = 10 mm)
    _add_var(vs, "BuildingWidth", "App::PropertyLength", "Primary", 4200.0, "Empty Building Width (X span)")
    _add_var(vs, "PeakHeight", "App::PropertyLength", "Primary", 2926.5, "EmptyPeak (ridge peak Z)")
    _add_var(vs, "PurlinPos", "App::PropertyLength", "Primary", 3100.0, "EmptyPurlin (right purlin X)")
    _add_var(vs, "Overhang", "App::PropertyLength", "Primary", 300.0, "Empty Overhang Upper Part (gable overhang Y)")

    # Building & timber dimensions
    _add_var(vs, "BuildingLength", "App::PropertyLength", "Dimensions", 5400.0, "Garage Y length")
    _add_var(vs, "BaySpacing", "App::PropertyLength", "Dimensions", 1750.0, "Post bay spacing along Y")
    _add_var(vs, "EaveOverhang", "App::PropertyLength", "Dimensions", 420.0, "Eave overhang along X")
    _add_var(vs, "PostSize", "App::PropertyLength", "Timber", 150.0, "Post width/depth")
    _add_var(vs, "PostHeight", "App::PropertyLength", "Timber", 2000.0, "Post height to wall plate")
    _add_var(vs, "WallPlateHeight", "App::PropertyLength", "Timber", 200.0, "Wall plate height")
    _add_var(vs, "BeamWidth", "App::PropertyLength", "Timber", 150.0, "Purlin / ridge beam width")
    _add_var(vs, "BeamHeight", "App::PropertyLength", "Timber", 200.0, "Purlin / ridge beam height")
    _add_var(vs, "QueenPostSize", "App::PropertyLength", "Timber", 100.0, "Queen/king post width/depth")
    _add_var(vs, "TieBeamRadius", "App::PropertyLength", "Timber", 90.0, "Arched tie beam radius")
    _add_var(vs, "TieBeamCamber", "App::PropertyLength", "Timber", 220.0, "Arched tie beam mid-span rise")

    # Roof & walls
    _add_var(vs, "RoofSheathingThick", "App::PropertyLength", "Roof", 25.0, "Roof sheathing thickness")
    _add_var(vs, "RoofOuterThick", "App::PropertyLength", "Roof", 175.0, "Outer roof assembly thickness")
    _add_var(vs, "FasciaWidth", "App::PropertyLength", "Roof", 25.0, "Fascia board thickness")
    _add_var(vs, "FasciaHeight", "App::PropertyLength", "Roof", 225.0, "Fascia board vertical drop")
    _add_var(vs, "WallThickness", "App::PropertyLength", "Walls", 200.0, "Exterior wall thickness")
    _add_var(vs, "SlabThickness", "App::PropertyLength", "Slab", 188.0, "Concrete slab thickness")
    _add_var(vs, "SlabMargin", "App::PropertyLength", "Slab", 740.0, "Slab apron margin around walls")

    # Openings
    _add_var(vs, "GarageDoorWidth", "App::PropertyLength", "Openings", 2740.0, "Front garage door width")
    _add_var(vs, "GarageDoorHeight", "App::PropertyLength", "Openings", 2118.0, "Front garage door height")
    _add_var(vs, "SideDoorWidth", "App::PropertyLength", "Openings", 962.0, "Left side door width")
    _add_var(vs, "SideDoorHeight", "App::PropertyLength", "Openings", 1581.0, "Left side door height")
    _add_var(vs, "SideDoorY", "App::PropertyLength", "Openings", 411.0, "Left side door Y start")
    _add_var(vs, "SideWindowWidth", "App::PropertyLength", "Openings", 1440.0, "Left side window width")
    _add_var(vs, "SideWindowHeight", "App::PropertyLength", "Openings", 894.0, "Left side window height")
    _add_var(vs, "SideWindowY", "App::PropertyLength", "Openings", 1996.0, "Left side window Y start")
    _add_var(vs, "SideWindowZ", "App::PropertyLength", "Openings", 869.0, "Left side window sill Z")
    _add_var(vs, "RearWindowWidth", "App::PropertyLength", "Openings", 930.0, "Rear gable window width")
    _add_var(vs, "RearWindowHeight", "App::PropertyLength", "Openings", 930.0, "Rear gable window height")
    _add_var(vs, "RearWindowZ", "App::PropertyLength", "Openings", 889.0, "Rear gable window sill Z")

    # Derived helper expressions in VarSet (computed cleanly from primary parameters)
    _add_var(vs, "PlateTopZ", "App::PropertyLength", "Derived", 2200.0, "Wall plate top Z")
    _set_expr(vs, "PlateTopZ", "PostHeight + WallPlateHeight")

    _add_var(vs, "HalfWidth", "App::PropertyLength", "Derived", 2100.0, "Half building width")
    _set_expr(vs, "HalfWidth", "BuildingWidth / 2")

    _add_var(vs, "RoofSlope", "App::PropertyFloat", "Derived", 0.34595, "Roof rise/run slope")
    _set_expr(vs, "RoofSlope", "(PeakHeight - PlateTopZ) / HalfWidth")

    _add_var(vs, "RoofPitchDeg", "App::PropertyAngle", "Derived", 19.08, "Roof pitch angle")
    _set_expr(vs, "RoofPitchDeg", "atan(RoofSlope)")

    _add_var(vs, "EaveZ", "App::PropertyLength", "Derived", 2054.7, "Roof underside Z at eave")
    _set_expr(vs, "EaveZ", "PlateTopZ - EaveOverhang * RoofSlope")

    _add_var(vs, "PurlinRoofZ", "App::PropertyLength", "Derived", 2580.5, "Roof underside Z at PurlinPos")
    _set_expr(vs, "PurlinRoofZ", "PeakHeight - abs(PurlinPos - HalfWidth) * RoofSlope")

    # 2. Master Skeleton Sketches
    master_plan = doc.addObject("Sketcher::SketchObject", "MasterPlan")
    master_plan.Placement = App.Placement(App.Vector(0, 0, 0), App.Rotation(0, 0, 0, 1))
    _add_rect(master_plan, "0", "0", "Parameters.BuildingWidth", "Parameters.BuildingLength", construction=False)
    _add_rect(
        master_plan,
        "-Parameters.EaveOverhang",
        "-Parameters.Overhang",
        "Parameters.BuildingWidth + Parameters.EaveOverhang",
        "Parameters.BuildingLength + Parameters.Overhang",
        construction=True,
    )
    # Centerline X = HalfWidth
    cl = master_plan.addGeometry(Part.LineSegment(App.Vector(2100, -300, 0), App.Vector(2100, 5700, 0)), True)
    master_plan.addConstraint(Sketcher.Constraint("Vertical", cl))
    c_cl = master_plan.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, cl, 1, 2100.0))
    master_plan.setExpression(f"Constraints[{c_cl}]", "Parameters.HalfWidth")
    if getattr(master_plan, "ViewObject", None) is not None:
        master_plan.ViewObject.Visibility = False

    master_sec = doc.addObject("Sketcher::SketchObject", "MasterCrossSection")
    master_sec.Placement = App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(1, 0, 0), 90))
    # Roof ridge triangle in XZ (X in sketch X, Z in sketch Y)
    r_left = master_sec.addGeometry(Part.LineSegment(App.Vector(-420, 2055, 0), App.Vector(2100, 2926.5, 0)), False)
    r_right = master_sec.addGeometry(Part.LineSegment(App.Vector(2100, 2926.5, 0), App.Vector(4620, 2055, 0)), False)
    r_base = master_sec.addGeometry(Part.LineSegment(App.Vector(-420, 2055, 0), App.Vector(4620, 2055, 0)), True)
    master_sec.addConstraint(Sketcher.Constraint("Coincident", r_left, 2, r_right, 1))
    master_sec.addConstraint(Sketcher.Constraint("Coincident", r_left, 1, r_base, 1))
    master_sec.addConstraint(Sketcher.Constraint("Coincident", r_right, 2, r_base, 2))
    master_sec.addConstraint(Sketcher.Constraint("Horizontal", r_base))
    cx_el = master_sec.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, r_left, 1, -420.0))
    cy_el = master_sec.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, r_left, 1, 2055.0))
    cx_pk = master_sec.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, r_left, 2, 2100.0))
    cy_pk = master_sec.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, r_left, 2, 2926.5))
    cx_er = master_sec.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, r_right, 2, 4620.0))
    master_sec.setExpression(f"Constraints[{cx_el}]", "-Parameters.EaveOverhang")
    master_sec.setExpression(f"Constraints[{cy_el}]", "Parameters.EaveZ")
    master_sec.setExpression(f"Constraints[{cx_pk}]", "Parameters.HalfWidth")
    master_sec.setExpression(f"Constraints[{cy_pk}]", "Parameters.PeakHeight")
    master_sec.setExpression(f"Constraints[{cx_er}]", "Parameters.BuildingWidth + Parameters.EaveOverhang")
    if getattr(master_sec, "ViewObject", None) is not None:
        master_sec.ViewObject.Visibility = False

    # Colors
    WOOD_POST = (0.72, 0.52, 0.30)
    WOOD_BEAM = (0.78, 0.58, 0.34)
    WOOD_ARCH = (0.68, 0.46, 0.25)
    ROOF_DECK = (0.82, 0.72, 0.52)
    ROOF_OUTER = (0.28, 0.34, 0.38)
    FASCIA_COL = (0.90, 0.88, 0.84)
    WALL_COL = (0.86, 0.84, 0.78)
    SLAB_COL = (0.58, 0.59, 0.60)

    # 3. Timber Frame Group
    timber_grp = doc.addObject("App::Part", "TimberFrame")

    # Posts (4 on left + mirrored 4 on right)
    post_l = _make_box_body(
        doc,
        "Post_L",
        "0",
        "0",
        "Parameters.PostSize",
        "Parameters.PostSize",
        "0",
        "Parameters.PostHeight",
        color=WOOD_POST,
    )
    post_l.Visibility = False
    posts_l = _make_y_array(doc, "Posts_Left", post_l, count=4, step_expr="Parameters.BaySpacing")
    posts_r = _make_mirror(doc, "Posts_Right", posts_l, base_x_expr="Parameters.HalfWidth", color=WOOD_POST)

    # Wall Plates
    plate_l = _make_box_body(
        doc,
        "WallPlate_L",
        "0",
        "-Parameters.Overhang",
        "Parameters.PostSize",
        "Parameters.BuildingLength + Parameters.Overhang",
        "Parameters.PostHeight",
        "Parameters.WallPlateHeight",
        color=WOOD_BEAM,
    )
    plate_r = _make_mirror(doc, "WallPlate_R", plate_l, base_x_expr="Parameters.HalfWidth", color=WOOD_BEAM)

    # Arched Tie Beams (AdditivePipe along 3-point Arc in XZ plane, arrayed x4)
    tie_body = doc.addObject("PartDesign::Body", "TieBeam")
    tie_path = doc.addObject("Sketcher::SketchObject", "TieBeamPath")
    tie_body.addObject(tie_path)
    tie_path.AttachmentSupport = [(_body_plane(tie_body, "XZ_Plane"), "")]
    tie_path.MapMode = "FlatFace"
    _set_expr(tie_path, "AttachmentOffset.Base.z", "-Parameters.PostSize / 2")
    arc = tie_path.addGeometry(
        Part.ArcOfCircle(
            App.Vector(4200, 2200, 0),
            App.Vector(2100, 2420, 0),
            App.Vector(0, 2200, 0),
        ),
        False,
    )
    # Constrain arc endpoints at (0, PlateTopZ) and (BuildingWidth, PlateTopZ), midpoint at (HalfWidth, PlateTopZ + TieBeamCamber)
    c_sx = tie_path.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, arc, 1, 4200.0))
    c_sy = tie_path.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, arc, 1, 2200.0))
    c_ex = tie_path.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, arc, 2, 0.0))
    c_ey = tie_path.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, arc, 2, 2200.0))
    # Point on arc at midpoint
    mid_pt = tie_path.addGeometry(Part.Point(App.Vector(2100, 2420, 0)), False)
    tie_path.addConstraint(Sketcher.Constraint("PointOnObject", mid_pt, 1, arc))
    c_mx = tie_path.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, mid_pt, 1, 2100.0))
    c_my = tie_path.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, mid_pt, 1, 2420.0))
    tie_path.setExpression(f"Constraints[{c_sx}]", "Parameters.BuildingWidth")
    tie_path.setExpression(f"Constraints[{c_sy}]", "Parameters.PlateTopZ")
    tie_path.setExpression(f"Constraints[{c_ex}]", "0")
    tie_path.setExpression(f"Constraints[{c_ey}]", "Parameters.PlateTopZ")
    tie_path.setExpression(f"Constraints[{c_mx}]", "Parameters.HalfWidth")
    tie_path.setExpression(f"Constraints[{c_my}]", "Parameters.PlateTopZ + Parameters.TieBeamCamber")
    tie_path.recompute()

    tie_prof = doc.addObject("Sketcher::SketchObject", "TieBeamProfile")
    tie_body.addObject(tie_prof)
    tie_prof.AttachmentSupport = [(tie_path, "Edge1")]
    tie_prof.MapMode = "NormalToEdge"
    circ = tie_prof.addGeometry(Part.Circle(App.Vector(0, 0, 0), App.Vector(0, 0, 1), 90.0), False)
    tie_prof.addConstraint(Sketcher.Constraint("Coincident", circ, 3, -1, 1))
    c_rad = tie_prof.addConstraint(Sketcher.Constraint("Radius", circ, 90.0))
    tie_prof.setExpression(f"Constraints[{c_rad}]", "Parameters.TieBeamRadius")

    tie_pipe = doc.addObject("PartDesign::AdditivePipe", "TieBeamPipe")
    tie_body.addObject(tie_pipe)
    tie_pipe.Profile = tie_prof
    tie_pipe.Spine = (tie_path, ["Edge1"])
    tie_pipe.Mode = "Frenet"
    if getattr(tie_body, "ViewObject", None) is not None:
        tie_body.ViewObject.ShapeColor = WOOD_ARCH
    tie_body.Visibility = False
    tie_beams = _make_y_array(doc, "TieBeams", tie_body, count=4, step_expr="Parameters.BaySpacing")

    # Ridge Queen Posts (center) + Ridge Beam
    r_qpost = _make_box_body(
        doc,
        "RidgeQueenPost",
        "Parameters.HalfWidth - Parameters.QueenPostSize / 2",
        "Parameters.PostSize / 2 - Parameters.QueenPostSize / 2",
        "Parameters.HalfWidth + Parameters.QueenPostSize / 2",
        "Parameters.PostSize / 2 + Parameters.QueenPostSize / 2",
        "Parameters.PlateTopZ + Parameters.TieBeamCamber - 20 mm",
        "Parameters.PeakHeight - Parameters.BeamHeight - (Parameters.PlateTopZ + Parameters.TieBeamCamber - 20 mm)",
        color=WOOD_POST,
    )
    r_qpost.Visibility = False
    r_qposts = _make_y_array(doc, "RidgeQueenPosts", r_qpost, count=4, step_expr="Parameters.BaySpacing")

    ridge_beam = _make_box_body(
        doc,
        "RidgeBeam",
        "Parameters.HalfWidth - Parameters.BeamWidth / 2",
        "-Parameters.Overhang",
        "Parameters.HalfWidth + Parameters.BeamWidth / 2",
        "Parameters.BuildingLength + Parameters.Overhang",
        "Parameters.PeakHeight - Parameters.BeamHeight",
        "Parameters.BeamHeight",
        color=WOOD_BEAM,
    )

    # Purlin Queen Posts + Purlins (Right + mirrored Left)
    p_qpost_r = _make_box_body(
        doc,
        "PurlinQueenPost_R",
        "Parameters.PurlinPos - Parameters.QueenPostSize / 2",
        "Parameters.PostSize / 2 - Parameters.QueenPostSize / 2",
        "Parameters.PurlinPos + Parameters.QueenPostSize / 2",
        "Parameters.PostSize / 2 + Parameters.QueenPostSize / 2",
        "Parameters.PlateTopZ",
        "Parameters.PurlinRoofZ - Parameters.BeamHeight - Parameters.PlateTopZ",
        color=WOOD_POST,
    )
    p_qpost_r.Visibility = False
    p_qposts_r = _make_y_array(doc, "PurlinQueenPosts_R", p_qpost_r, count=4, step_expr="Parameters.BaySpacing")
    p_qposts_l = _make_mirror(doc, "PurlinQueenPosts_L", p_qposts_r, base_x_expr="Parameters.HalfWidth", color=WOOD_POST)

    purlin_r = _make_box_body(
        doc,
        "Purlin_R",
        "Parameters.PurlinPos - Parameters.BeamWidth / 2",
        "-Parameters.Overhang",
        "Parameters.PurlinPos + Parameters.BeamWidth / 2",
        "Parameters.BuildingLength + Parameters.Overhang",
        "Parameters.PurlinRoofZ - Parameters.BeamHeight",
        "Parameters.BeamHeight",
        color=WOOD_BEAM,
    )
    purlin_l = _make_mirror(doc, "Purlin_L", purlin_r, base_x_expr="Parameters.HalfWidth", color=WOOD_BEAM)

    timber_grp.addObjects([posts_l, posts_r, plate_l, plate_r, tie_beams, r_qposts, ridge_beam, p_qposts_r, p_qposts_l, purlin_r, purlin_l])

    # 4. Roof & Fascia Group
    roof_grp = doc.addObject("App::Part", "Roof")

    def _make_sloped_roof_layer(name: str, z_bot_off_expr: str, z_top_off_expr: str, color: tuple[float, float, float]):
        body = doc.addObject("PartDesign::Body", name)
        sk = doc.addObject("Sketcher::SketchObject", f"{name}Sketch")
        body.addObject(sk)
        sk.AttachmentSupport = [(_body_plane(body, "XZ_Plane"), "")]
        sk.MapMode = "FlatFace"
        _set_expr(sk, "AttachmentOffset.Base.z", "Parameters.Overhang")
        # Quad in XZ (sketch X = world X, sketch Y = world Z)
        l0 = sk.addGeometry(Part.LineSegment(App.Vector(-420, 2055, 0), App.Vector(2100, 2926.5, 0)), False)
        l1 = sk.addGeometry(Part.LineSegment(App.Vector(2100, 2926.5, 0), App.Vector(2100, 2951.5, 0)), False)
        l2 = sk.addGeometry(Part.LineSegment(App.Vector(2100, 2951.5, 0), App.Vector(-420, 2080, 0)), False)
        l3 = sk.addGeometry(Part.LineSegment(App.Vector(-420, 2080, 0), App.Vector(-420, 2055, 0)), False)
        sk.addConstraint(Sketcher.Constraint("Coincident", l0, 2, l1, 1))
        sk.addConstraint(Sketcher.Constraint("Coincident", l1, 2, l2, 1))
        sk.addConstraint(Sketcher.Constraint("Coincident", l2, 2, l3, 1))
        sk.addConstraint(Sketcher.Constraint("Coincident", l3, 2, l0, 1))
        sk.addConstraint(Sketcher.Constraint("Vertical", l1))
        sk.addConstraint(Sketcher.Constraint("Vertical", l3))

        cx0 = sk.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, l0, 1, -420.0))
        cy0 = sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, l0, 1, 2055.0))
        cx1 = sk.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, l0, 2, 2100.0))
        cy1 = sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, l0, 2, 2926.5))
        cy2 = sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, l1, 2, 2951.5))
        cy3 = sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, l2, 2, 2080.0))
        sk.setExpression(f"Constraints[{cx0}]", "-Parameters.EaveOverhang")
        sk.setExpression(f"Constraints[{cy0}]", f"Parameters.EaveZ + ({z_bot_off_expr})")
        sk.setExpression(f"Constraints[{cx1}]", "Parameters.HalfWidth")
        sk.setExpression(f"Constraints[{cy1}]", f"Parameters.PeakHeight + ({z_bot_off_expr})")
        sk.setExpression(f"Constraints[{cy2}]", f"Parameters.PeakHeight + ({z_top_off_expr})")
        sk.setExpression(f"Constraints[{cy3}]", f"Parameters.EaveZ + ({z_top_off_expr})")

        pad = doc.addObject("PartDesign::Pad", f"{name}Pad")
        body.addObject(pad)
        pad.Profile = sk
        pad.Type = 0
        pad.Reversed = True  # XZ_Plane normal is -Y, so Reversed=True pads toward +Y!
        _set_expr(pad, "Length", "Parameters.BuildingLength + 2 * Parameters.Overhang")
        if getattr(body, "ViewObject", None) is not None:
            body.ViewObject.ShapeColor = color
        return body

    sheath_l = _make_sloped_roof_layer("RoofSheathing_L", "0 mm", "Parameters.RoofSheathingThick", ROOF_DECK)
    sheath_r = _make_mirror(doc, "RoofSheathing_R", sheath_l, base_x_expr="Parameters.HalfWidth", color=ROOF_DECK)

    outer_l = _make_sloped_roof_layer(
        "RoofOuter_L",
        "Parameters.RoofSheathingThick",
        "Parameters.RoofSheathingThick + Parameters.RoofOuterThick",
        ROOF_OUTER,
    )
    outer_r = _make_mirror(doc, "RoofOuter_R", outer_l, base_x_expr="Parameters.HalfWidth", color=ROOF_OUTER)

    # Eave Fascia (Left + Right)
    eave_fascia_l = _make_box_body(
        doc,
        "EaveFascia_L",
        "-Parameters.EaveOverhang - Parameters.FasciaWidth",
        "-Parameters.Overhang - Parameters.FasciaWidth",
        "-Parameters.EaveOverhang",
        "Parameters.BuildingLength + Parameters.Overhang + Parameters.FasciaWidth",
        "Parameters.EaveZ + Parameters.RoofSheathingThick + Parameters.RoofOuterThick - Parameters.FasciaHeight",
        "Parameters.FasciaHeight",
        color=FASCIA_COL,
    )
    eave_fascia_r = _make_mirror(doc, "EaveFascia_R", eave_fascia_l, base_x_expr="Parameters.HalfWidth", color=FASCIA_COL)

    # Gable Rake Fascia (Front + Back)
    gable_fascia_fl = doc.addObject("PartDesign::Body", "GableFascia_FL")
    gf_sk = doc.addObject("Sketcher::SketchObject", "GableFasciaSketch")
    gable_fascia_fl.addObject(gf_sk)
    gf_sk.AttachmentSupport = [(_body_plane(gable_fascia_fl, "XZ_Plane"), "")]
    gf_sk.MapMode = "FlatFace"
    _set_expr(gf_sk, "AttachmentOffset.Base.z", "Parameters.Overhang")
    gl0 = gf_sk.addGeometry(Part.LineSegment(App.Vector(-420, 2030, 0), App.Vector(2100, 2901.5, 0)), False)
    gl1 = gf_sk.addGeometry(Part.LineSegment(App.Vector(2100, 2901.5, 0), App.Vector(2100, 3126.5, 0)), False)
    gl2 = gf_sk.addGeometry(Part.LineSegment(App.Vector(2100, 3126.5, 0), App.Vector(-420, 2255, 0)), False)
    gl3 = gf_sk.addGeometry(Part.LineSegment(App.Vector(-420, 2255, 0), App.Vector(-420, 2030, 0)), False)
    gf_sk.addConstraint(Sketcher.Constraint("Coincident", gl0, 2, gl1, 1))
    gf_sk.addConstraint(Sketcher.Constraint("Coincident", gl1, 2, gl2, 1))
    gf_sk.addConstraint(Sketcher.Constraint("Coincident", gl2, 2, gl3, 1))
    gf_sk.addConstraint(Sketcher.Constraint("Coincident", gl3, 2, gl0, 1))
    gf_sk.addConstraint(Sketcher.Constraint("Vertical", gl1))
    gf_sk.addConstraint(Sketcher.Constraint("Vertical", gl3))
    gcx0 = gf_sk.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, gl0, 1, -420.0))
    gcy0 = gf_sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, gl0, 1, 2030.0))
    gcx1 = gf_sk.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, gl0, 2, 2100.0))
    gcy1 = gf_sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, gl0, 2, 2901.5))
    gcy2 = gf_sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, gl1, 2, 3126.5))
    gcy3 = gf_sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, gl2, 2, 2255.0))
    gf_sk.setExpression(f"Constraints[{gcx0}]", "-Parameters.EaveOverhang")
    gf_sk.setExpression(f"Constraints[{gcy0}]", "Parameters.EaveZ + Parameters.RoofSheathingThick + Parameters.RoofOuterThick - Parameters.FasciaHeight")
    gf_sk.setExpression(f"Constraints[{gcx1}]", "Parameters.HalfWidth")
    gf_sk.setExpression(f"Constraints[{gcy1}]", "Parameters.PeakHeight + Parameters.RoofSheathingThick + Parameters.RoofOuterThick - Parameters.FasciaHeight")
    gf_sk.setExpression(f"Constraints[{gcy2}]", "Parameters.PeakHeight + Parameters.RoofSheathingThick + Parameters.RoofOuterThick")
    gf_sk.setExpression(f"Constraints[{gcy3}]", "Parameters.EaveZ + Parameters.RoofSheathingThick + Parameters.RoofOuterThick")
    gf_pad = doc.addObject("PartDesign::Pad", "GableFasciaPad")
    gable_fascia_fl.addObject(gf_pad)
    gf_pad.Profile = gf_sk
    gf_pad.Type = 0
    _set_expr(gf_pad, "Length", "Parameters.FasciaWidth")
    if getattr(gable_fascia_fl, "ViewObject", None) is not None:
        gable_fascia_fl.ViewObject.ShapeColor = FASCIA_COL

    gable_fascia_fr = _make_mirror(doc, "GableFascia_FR", gable_fascia_fl, base_x_expr="Parameters.HalfWidth", color=FASCIA_COL)
    gable_fascia_bl = _make_mirror(doc, "GableFascia_BL", gable_fascia_fl, base_y_expr="Parameters.BuildingLength / 2", normal=(0.0, 1.0, 0.0), color=FASCIA_COL)
    gable_fascia_br = _make_mirror(doc, "GableFascia_BR", gable_fascia_fr, base_y_expr="Parameters.BuildingLength / 2", normal=(0.0, 1.0, 0.0), color=FASCIA_COL)

    roof_grp.addObjects([sheath_l, sheath_r, outer_l, outer_r, eave_fascia_l, eave_fascia_r, gable_fascia_fl, gable_fascia_fr, gable_fascia_bl, gable_fascia_br])

    # 5. Slab & Enclosure Walls with Openings
    enc_grp = doc.addObject("App::Part", "Enclosure")

    slab = _make_box_body(
        doc,
        "ConcreteSlab",
        "-Parameters.SlabMargin",
        "-Parameters.SlabMargin",
        "Parameters.BuildingWidth + Parameters.SlabMargin",
        "Parameters.BuildingLength + Parameters.SlabMargin",
        "-Parameters.SlabThickness / 2",
        "Parameters.SlabThickness",
        color=SLAB_COL,
    )

    # Left Side Wall + Side Door Pocket + Side Window Pocket
    side_wall_l = _make_box_body(
        doc,
        "SideWall_L",
        "-Parameters.WallThickness",
        "0",
        "0",
        "Parameters.BuildingLength",
        "0",
        "Parameters.PlateTopZ",
        color=WALL_COL,
    )
    # Pocket for Side Door & Side Window on YZ plane
    sw_cut_sk = doc.addObject("Sketcher::SketchObject", "SideWallOpeningsSketch")
    side_wall_l.addObject(sw_cut_sk)
    sw_cut_sk.AttachmentSupport = [(_body_plane(side_wall_l, "YZ_Plane"), "")]
    sw_cut_sk.MapMode = "FlatFace"
    _set_expr(sw_cut_sk, "AttachmentOffset.Base.z", "0")
    # Note: YZ_Plane local X = world Y, local Y = world Z
    _add_rect(
        sw_cut_sk,
        "Parameters.SideDoorY",
        "0",
        "Parameters.SideDoorY + Parameters.SideDoorWidth",
        "Parameters.SideDoorHeight",
    )
    _add_rect(
        sw_cut_sk,
        "Parameters.SideWindowY",
        "Parameters.SideWindowZ",
        "Parameters.SideWindowY + Parameters.SideWindowWidth",
        "Parameters.SideWindowZ + Parameters.SideWindowHeight",
    )
    sw_pocket = doc.addObject("PartDesign::Pocket", "SideWallOpeningsPocket")
    side_wall_l.addObject(sw_pocket)
    sw_pocket.Profile = sw_cut_sk
    sw_pocket.Type = 1  # ThroughAll
    sw_pocket.SideType = "Symmetric"

    # Right Side Wall (solid, no openings)
    side_wall_r = _make_box_body(
        doc,
        "SideWall_R",
        "Parameters.BuildingWidth",
        "0",
        "Parameters.BuildingWidth + Parameters.WallThickness",
        "Parameters.BuildingLength",
        "0",
        "Parameters.PlateTopZ",
        color=WALL_COL,
    )

    def _make_gable_wall(name: str, y_plane_expr: str, reversed_pad: bool):
        body = doc.addObject("PartDesign::Body", name)
        sk = doc.addObject("Sketcher::SketchObject", f"{name}Sketch")
        body.addObject(sk)
        sk.AttachmentSupport = [(_body_plane(body, "XZ_Plane"), "")]
        sk.MapMode = "FlatFace"
        _set_expr(sk, "AttachmentOffset.Base.z", y_plane_expr)
        # Pentagon gable profile in XZ
        p0 = sk.addGeometry(Part.LineSegment(App.Vector(-200, 0, 0), App.Vector(4400, 0, 0)), False)
        p1 = sk.addGeometry(Part.LineSegment(App.Vector(4400, 0, 0), App.Vector(4400, 2200, 0)), False)
        p2 = sk.addGeometry(Part.LineSegment(App.Vector(4400, 2200, 0), App.Vector(2100, 2926.5, 0)), False)
        p3 = sk.addGeometry(Part.LineSegment(App.Vector(2100, 2926.5, 0), App.Vector(-200, 2200, 0)), False)
        p4 = sk.addGeometry(Part.LineSegment(App.Vector(-200, 2200, 0), App.Vector(-200, 0, 0)), False)
        sk.addConstraint(Sketcher.Constraint("Coincident", p0, 2, p1, 1))
        sk.addConstraint(Sketcher.Constraint("Coincident", p1, 2, p2, 1))
        sk.addConstraint(Sketcher.Constraint("Coincident", p2, 2, p3, 1))
        sk.addConstraint(Sketcher.Constraint("Coincident", p3, 2, p4, 1))
        sk.addConstraint(Sketcher.Constraint("Coincident", p4, 2, p0, 1))
        sk.addConstraint(Sketcher.Constraint("Horizontal", p0))
        sk.addConstraint(Sketcher.Constraint("Vertical", p1))
        sk.addConstraint(Sketcher.Constraint("Vertical", p4))

        cx0 = sk.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, p0, 1, -200.0))
        cy0 = sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, p0, 1, 0.0))
        cx1 = sk.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, p1, 1, 4400.0))
        cy1 = sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, p1, 2, 2200.0))
        cx2 = sk.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, p2, 2, 2100.0))
        cy2 = sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, p2, 2, 2926.5))
        cy3 = sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, p3, 2, 2200.0))
        sk.setExpression(f"Constraints[{cx0}]", "-Parameters.WallThickness")
        sk.setExpression(f"Constraints[{cy0}]", "0")
        sk.setExpression(f"Constraints[{cx1}]", "Parameters.BuildingWidth + Parameters.WallThickness")
        sk.setExpression(f"Constraints[{cy1}]", "Parameters.PlateTopZ")
        sk.setExpression(f"Constraints[{cx2}]", "Parameters.HalfWidth")
        sk.setExpression(f"Constraints[{cy2}]", "Parameters.PeakHeight")
        sk.setExpression(f"Constraints[{cy3}]", "Parameters.PlateTopZ")

        pad = doc.addObject("PartDesign::Pad", f"{name}Pad")
        body.addObject(pad)
        pad.Profile = sk
        pad.Type = 0
        pad.Reversed = reversed_pad
        _set_expr(pad, "Length", "Parameters.WallThickness")
        if getattr(body, "ViewObject", None) is not None:
            body.ViewObject.ShapeColor = WALL_COL
        return body

    # Front Gable Wall (Y = -200..0) + Garage Door Pocket
    front_wall = _make_gable_wall("FrontGableWall", "0", reversed_pad=False)
    fg_cut_sk = doc.addObject("Sketcher::SketchObject", "GarageDoorSketch")
    front_wall.addObject(fg_cut_sk)
    fg_cut_sk.AttachmentSupport = [(_body_plane(front_wall, "XZ_Plane"), "")]
    fg_cut_sk.MapMode = "FlatFace"
    _add_rect(
        fg_cut_sk,
        "Parameters.HalfWidth - Parameters.GarageDoorWidth / 2",
        "0",
        "Parameters.HalfWidth + Parameters.GarageDoorWidth / 2",
        "Parameters.GarageDoorHeight",
    )
    fg_pocket = doc.addObject("PartDesign::Pocket", "GarageDoorPocket")
    front_wall.addObject(fg_pocket)
    fg_pocket.Profile = fg_cut_sk
    fg_pocket.Type = 1  # ThroughAll
    fg_pocket.SideType = "Symmetric"

    # Back Gable Wall (Y = 5400..5600) + Rear Window Pocket
    back_wall = _make_gable_wall("BackGableWall", "-Parameters.BuildingLength", reversed_pad=True)
    bg_cut_sk = doc.addObject("Sketcher::SketchObject", "RearWindowSketch")
    back_wall.addObject(bg_cut_sk)
    bg_cut_sk.AttachmentSupport = [(_body_plane(back_wall, "XZ_Plane"), "")]
    bg_cut_sk.MapMode = "FlatFace"
    _add_rect(
        bg_cut_sk,
        "Parameters.HalfWidth - Parameters.RearWindowWidth / 2",
        "Parameters.RearWindowZ",
        "Parameters.HalfWidth + Parameters.RearWindowWidth / 2",
        "Parameters.RearWindowZ + Parameters.RearWindowHeight",
    )
    bg_pocket = doc.addObject("PartDesign::Pocket", "RearWindowPocket")
    back_wall.addObject(bg_pocket)
    bg_pocket.Profile = bg_cut_sk
    bg_pocket.Type = 1  # ThroughAll
    bg_pocket.SideType = "Symmetric"

    enc_grp.addObjects([slab, side_wall_l, side_wall_r, front_wall, back_wall])

    doc.recompute()
    return doc


def verify_solids(doc) -> list[str]:
    errors = []
    skip_types = ("Sketcher::SketchObject", "App::Origin", "App::Line", "App::Plane", "App::Part", "PartDesign::CoordinateSystem")
    for obj in doc.Objects:
        if hasattr(obj, "State") and "Invalid" in obj.State:
            errors.append(f"{obj.Name}: State={obj.State}")
        if obj.TypeId in skip_types or obj.Name.startswith("Origin"):
            continue
        if hasattr(obj, "Shape") and not obj.Shape.isNull():
            if not obj.Shape.isValid():
                errors.append(f"{obj.Name}: Shape.isValid() == False")
            if len(obj.Shape.Solids) == 0:
                errors.append(f"{obj.Name}: 0 solids")
    return errors


def verify_parametricity(doc) -> None:
    vs = doc.Parameters
    tests = [
        ("BuildingWidth", 5200.0),
        ("PeakHeight", 3400.0),
        ("PurlinPos", 3500.0),
        ("Overhang", 500.0),
    ]
    originals = {name: float(getattr(vs, name).Value) for name, _ in tests}
    try:
        for name, val in tests:
            setattr(vs, name, val)
            rc = doc.recompute()
            errs = verify_solids(doc)
            if errs:
                raise RuntimeError(f"Parametric check failed for {name}={val}: {errs}")
            print(f"[parametric OK] {name}={val} -> recomputed {rc} objects, all solids valid")
    finally:
        for name, val in originals.items():
            setattr(vs, name, val)
        doc.recompute()


def setup_gui(doc) -> None:
    if not App.GuiUp:
        return
    import FreeCADGui as Gui
    try:
        from PySide6 import QtWidgets
    except ImportError:
        from PySide2 import QtWidgets

    for obj in doc.Objects:
        if obj.TypeId == "Sketcher::SketchObject" and getattr(obj, "ViewObject", None) is not None:
            obj.ViewObject.Visibility = False
    Gui.ActiveDocument = Gui.getDocument(doc.Name)
    view = Gui.activeDocument().activeView()
    view.setCameraType("Orthographic")
    # Upright front-left-top 3/4 view showing garage door (-Y), side door/window (-X), and roof (+Z)
    rot = App.Rotation(App.Vector(0, 0, 1), -35) * App.Rotation(App.Vector(1, 0, 0), 65)
    view.setCameraOrientation(rot.Q)
    QtWidgets.QApplication.processEvents()
    view.fitAll()
    QtWidgets.QApplication.processEvents()


def main() -> None:
    doc = build_document()
    errs = verify_solids(doc)
    if errs:
        raise RuntimeError(f"Nominal solid validation failed: {errs}")
    print(f"[nominal OK] {len(doc.Objects)} objects, all solids valid")

    if not App.GuiUp:
        verify_parametricity(doc)
        doc.saveAs(str(FCSTD_PATH))
        print(f"Saved {FCSTD_PATH}")
    else:
        setup_gui(doc)


if __name__ == "__main__":
    main()

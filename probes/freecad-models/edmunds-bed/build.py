#!/usr/bin/env python3
"""Build a parametric FreeCAD 1.1.4 reference model of Edmund's lofted bed.

Source: /Users/Will/Documents/SketchUp/edmunds bed.skp

Run headless:
    /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd probes/freecad-models/edmunds-bed/build.py

Render GUI screenshot:
    python3 tools/freecad_probe.py --gui probes/freecad-models/edmunds-bed/preview.png probes/freecad-models/edmunds-bed/build.py -- --gui-prep
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

import Draft
import FreeCAD as App
import Part
import Sketcher

HERE = Path(__file__).resolve().parent
OUT_FCSTD = HERE / "edmunds-bed.FCStd"


def _add_var(vs, name: str, prop_type: str, group: str, value, doc_str: str = "") -> None:
    vs.addProperty(prop_type, name, group, doc_str)
    setattr(vs, name, value)


def create_parameters(doc: App.Document):
    vs = doc.addObject("App::VarSet", "Parameters")
    vs.Label = "Parameters"

    # Mattress (Twin, in mm)
    _add_var(vs, "MattressWidth", "App::PropertyLength", "Mattress", 971.55, "Twin mattress width (38.25 in)")
    _add_var(vs, "MattressLength", "App::PropertyLength", "Mattress", 1892.30, "Twin mattress length (74.5 in)")
    _add_var(vs, "MattressHeight", "App::PropertyLength", "Mattress", 228.60, "Mattress thickness (9.0 in)")

    # Frame panels (2x8 nominal -> 2.0 x 7.5 in)
    _add_var(vs, "PanelThickness", "App::PropertyLength", "Frame", 50.80, "Side/end panel thickness (2.0 in)")
    _add_var(vs, "PanelHeight", "App::PropertyLength", "Frame", 190.50, "Side/end panel height (7.5 in)")
    _add_var(vs, "BedElevation", "App::PropertyLength", "Frame", 1444.71, "Height of bed bottom above floor")
    _add_var(vs, "CeilingHeight", "App::PropertyLength", "Frame", 2438.40, "Room ceiling height (8 ft)")

    # Angled backrest / upper head panel
    _add_var(vs, "HeadrestOffsetY", "App::PropertyLength", "Headrest", 19.05, "Y offset of upper head panel from head panel")
    _add_var(vs, "HeadrestOffsetZ", "App::PropertyLength", "Headrest", 288.88, "Z offset of upper head panel origin above bed bottom")
    _add_var(vs, "HeadrestTiltDeg", "App::PropertyAngle", "Headrest", 21.90, "Tilt angle of upper head panel")

    # Ceiling support posts (3/4 in diameter)
    _add_var(vs, "PostDiameter", "App::PropertyLength", "Posts", 19.05, "Support post diameter (0.75 in)")
    _add_var(vs, "PostInsetFromEnd", "App::PropertyLength", "Posts", 50.80, "Post centerline inset from inner end panel face")

    # Rope tie-down eyes
    _add_var(vs, "EyeThickness", "App::PropertyLength", "Eyes", 9.525, "Eye extrusion thickness (3/8 in)")
    _add_var(vs, "EyeInnerRadius", "App::PropertyLength", "Eyes", 6.35, "Eye inner bore radius (1/4 in)")
    _add_var(vs, "EyeOuterRadius", "App::PropertyLength", "Eyes", 12.65, "Eye outer ring radius (1/2 in)")
    _add_var(vs, "EyeStemWidth", "App::PropertyLength", "Eyes", 6.35, "Eye stem width (1/4 in)")
    _add_var(vs, "EyeCenterZ", "App::PropertyLength", "Eyes", 36.01, "Ring center Z above stem base")
    _add_var(vs, "EyeEmbedDepth", "App::PropertyLength", "Eyes", 19.05, "Depth eye stem embeds into panel top (3/4 in)")
    _add_var(vs, "EyeSpacing", "App::PropertyLength", "Eyes", 180.60, "Center-to-center spacing between eyes")
    _add_var(vs, "SideEyeStartY", "App::PropertyLength", "Eyes", 222.30, "First side eye Y from bed origin")
    _add_var(vs, "EndEyeStartX", "App::PropertyLength", "Eyes", 174.25, "First end eye X from bed origin")
    _add_var(vs, "SideEyeCount", "App::PropertyInteger", "Eyes", 7, "Number of eyes along right side panel")
    _add_var(vs, "EndEyeCount", "App::PropertyInteger", "Eyes", 5, "Number of eyes along foot end panel")

    return vs


def _constrain_rect(sk, x0: float, y0: float, w: float, h: float, w_expr: str, h_expr: str, tag: str):
    """Add an axis-aligned rectangle with width/height expressions and return its 4 line indices."""
    i0 = sk.addGeometry(Part.LineSegment(App.Vector(x0, y0, 0), App.Vector(x0 + w, y0, 0)), False)
    i1 = sk.addGeometry(Part.LineSegment(App.Vector(x0 + w, y0, 0), App.Vector(x0 + w, y0 + h, 0)), False)
    i2 = sk.addGeometry(Part.LineSegment(App.Vector(x0 + w, y0 + h, 0), App.Vector(x0, y0 + h, 0)), False)
    i3 = sk.addGeometry(Part.LineSegment(App.Vector(x0, y0 + h, 0), App.Vector(x0, y0, 0)), False)
    sk.addConstraint(Sketcher.Constraint("Coincident", i0, 2, i1, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", i1, 2, i2, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", i2, 2, i3, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", i3, 2, i0, 1))
    sk.addConstraint(Sketcher.Constraint("Horizontal", i0))
    sk.addConstraint(Sketcher.Constraint("Horizontal", i2))
    sk.addConstraint(Sketcher.Constraint("Vertical", i1))
    sk.addConstraint(Sketcher.Constraint("Vertical", i3))
    cw = sk.addConstraint(Sketcher.Constraint("DistanceX", i0, 1, i0, 2, w))
    sk.renameConstraint(cw, f"{tag}_W")
    sk.setExpression(f"Constraints.{tag}_W", w_expr)
    ch = sk.addConstraint(Sketcher.Constraint("DistanceY", i1, 1, i1, 2, h))
    sk.renameConstraint(ch, f"{tag}_H")
    sk.setExpression(f"Constraints.{tag}_H", h_expr)
    return i0, i1, i2, i3


def create_master_sketches(doc: App.Document, vs):
    # MasterPlan on XY plane: outer frame + inner mattress footprint
    plan = doc.addObject("Sketcher::SketchObject", "MasterPlan")
    plan.Label = "MasterPlan"
    plan.Placement = App.Placement(App.Vector(0, 0, 0), App.Rotation(0, 0, 0, 1))

    fw = vs.MattressWidth.Value + 2 * vs.PanelThickness.Value
    fl = vs.MattressLength.Value + 2 * vs.PanelThickness.Value
    o0, _, _, _ = _constrain_rect(
        plan, 0, 0, fw, fl,
        "Parameters.MattressWidth + 2 * Parameters.PanelThickness",
        "Parameters.MattressLength + 2 * Parameters.PanelThickness",
        "Frame",
    )
    plan.addConstraint(Sketcher.Constraint("Coincident", o0, 1, -1, 1))

    m0, _, _, _ = _constrain_rect(
        plan,
        vs.PanelThickness.Value,
        vs.PanelThickness.Value,
        vs.MattressWidth.Value,
        vs.MattressLength.Value,
        "Parameters.MattressWidth",
        "Parameters.MattressLength",
        "Mattress",
    )
    cx = plan.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, m0, 1, vs.PanelThickness.Value))
    plan.renameConstraint(cx, "MatX")
    plan.setExpression("Constraints.MatX", "Parameters.PanelThickness")
    cy = plan.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, m0, 1, vs.PanelThickness.Value))
    plan.renameConstraint(cy, "MatY")
    plan.setExpression("Constraints.MatY", "Parameters.PanelThickness")

    # MasterElevation on YZ plane (X-normal): floor, bed bottom, panel top, ceiling
    elev = doc.addObject("Sketcher::SketchObject", "MasterElevation")
    elev.Label = "MasterElevation"
    elev.Placement = App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(1, 1, 1), 120))

    # Reference vertical post line from panel top to ceiling at Y = PanelThickness + PostInsetFromEnd
    py = vs.PanelThickness.Value + vs.PostInsetFromEnd.Value
    z_panel_top = vs.BedElevation.Value + vs.PanelHeight.Value
    z_ceil = vs.CeilingHeight.Value
    pl = elev.addGeometry(Part.LineSegment(App.Vector(py, z_panel_top, 0), App.Vector(py, z_ceil, 0)), False)
    elev.addConstraint(Sketcher.Constraint("Vertical", pl))
    cpx = elev.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, pl, 1, py))
    elev.renameConstraint(cpx, "PostY")
    elev.setExpression("Constraints.PostY", "Parameters.PanelThickness + Parameters.PostInsetFromEnd")
    cpz1 = elev.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, pl, 1, z_panel_top))
    elev.renameConstraint(cpz1, "PanelTopZ")
    elev.setExpression("Constraints.PanelTopZ", "Parameters.BedElevation + Parameters.PanelHeight")
    cpz2 = elev.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, pl, 2, z_ceil))
    elev.renameConstraint(cpz2, "CeilingZ")
    elev.setExpression("Constraints.CeilingZ", "Parameters.CeilingHeight")

    return plan, elev


def make_box_body(doc: App.Document, name: str, w_init: float, l_init: float, h_init: float,
                  w_expr: str, l_expr: str, h_expr: str) -> App.DocumentObject:
    body = doc.addObject("PartDesign::Body", name)
    body.Label = name
    sk = body.newObject("Sketcher::SketchObject", f"{name}Sketch")
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[3], "")]  # XY_Plane
    sk.MapMode = "FlatFace"

    i0, _, _, _ = _constrain_rect(sk, 0, 0, w_init, l_init, w_expr, l_expr, name)
    sk.addConstraint(Sketcher.Constraint("Coincident", i0, 1, -1, 1))

    pad = body.newObject("PartDesign::Pad", f"{name}Pad")
    pad.Profile = sk
    pad.Length = h_init
    pad.setExpression("Length", h_expr)
    return body


def make_post_body(doc: App.Document, vs) -> App.DocumentObject:
    body = doc.addObject("PartDesign::Body", "Post")
    body.Label = "Post"
    sk = body.newObject("Sketcher::SketchObject", "PostSketch")
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[3], "")]  # XY_Plane
    sk.MapMode = "FlatFace"

    r = vs.PostDiameter.Value / 2.0
    c = sk.addGeometry(Part.Circle(App.Vector(0, 0, 0), App.Vector(0, 0, 1), r), False)
    sk.addConstraint(Sketcher.Constraint("Coincident", c, 3, -1, 1))
    cr = sk.addConstraint(Sketcher.Constraint("Radius", c, r))
    sk.renameConstraint(cr, "PostR")
    sk.setExpression("Constraints.PostR", "Parameters.PostDiameter / 2")

    pad = body.newObject("PartDesign::Pad", "PostPad")
    pad.Profile = sk
    pad.Length = vs.CeilingHeight.Value - vs.BedElevation.Value - vs.PanelHeight.Value
    pad.setExpression("Length", "Parameters.CeilingHeight - Parameters.BedElevation - Parameters.PanelHeight")
    return body


def make_eye_body(doc: App.Document, vs) -> App.DocumentObject:
    """Create the rope tie-down eye on the YZ plane, extruded symmetrically in X.

    Local origin (0, 0, 0) is at the bottom center of the stem.
    """
    body = doc.addObject("PartDesign::Body", "Eye")
    body.Label = "Eye"
    sk = body.newObject("Sketcher::SketchObject", "EyeSketch")
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[5], "")]  # YZ_Plane
    sk.MapMode = "FlatFace"

    r_in = vs.EyeInnerRadius.Value
    r_out = vs.EyeOuterRadius.Value
    zc = vs.EyeCenterZ.Value
    half_w = vs.EyeStemWidth.Value / 2.0
    # Height where the stem vertical edge intersects the outer circle
    dy = math.sqrt(max(r_out * r_out - half_w * half_w, 1.0))
    z_join = zc - dy
    theta_join = math.asin(half_w / r_out)
    # Arc from (-half_w, z_join) CCW? No, go CCW around top from right join to left join:
    # Start angle: -pi/2 + theta_join, End angle: 3*pi/2 - theta_join
    a_start = -math.pi / 2.0 + theta_join
    a_end = 1.5 * math.pi - theta_join

    p_bl = App.Vector(-half_w, 0.0, 0.0)
    p_br = App.Vector(half_w, 0.0, 0.0)
    p_jr = App.Vector(half_w, z_join, 0.0)
    p_jl = App.Vector(-half_w, z_join, 0.0)

    l_bot = sk.addGeometry(Part.LineSegment(p_bl, p_br), False)
    l_right = sk.addGeometry(Part.LineSegment(p_br, p_jr), False)
    arc = sk.addGeometry(
        Part.ArcOfCircle(Part.Circle(App.Vector(0, zc, 0), App.Vector(0, 0, 1), r_out), a_start, a_end),
        False,
    )
    l_left = sk.addGeometry(Part.LineSegment(p_jl, p_bl), False)

    sk.addConstraint(Sketcher.Constraint("Coincident", l_bot, 2, l_right, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", l_right, 2, arc, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", arc, 2, l_left, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", l_left, 2, l_bot, 1))

    sk.addConstraint(Sketcher.Constraint("Vertical", l_right))
    sk.addConstraint(Sketcher.Constraint("Vertical", l_left))
    sk.addConstraint(Sketcher.Constraint("PointOnObject", l_bot, 1, -1))  # bottom on X axis (sketch Y=0)
    sk.addConstraint(Sketcher.Constraint("Symmetric", l_bot, 1, l_bot, 2, -2))  # symmetric around sketch Y axis (also enforces horizontal)
    sk.addConstraint(Sketcher.Constraint("PointOnObject", arc, 3, -2))  # arc center on sketch Y axis

    cw = sk.addConstraint(Sketcher.Constraint("DistanceX", l_bot, 1, l_bot, 2, vs.EyeStemWidth.Value))
    sk.renameConstraint(cw, "StemW")
    sk.setExpression("Constraints.StemW", "Parameters.EyeStemWidth")

    cz = sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, arc, 3, zc))
    sk.renameConstraint(cz, "RingZ")
    sk.setExpression("Constraints.RingZ", "Parameters.EyeCenterZ")

    cro = sk.addConstraint(Sketcher.Constraint("Radius", arc, r_out))
    sk.renameConstraint(cro, "OuterR")
    sk.setExpression("Constraints.OuterR", "Parameters.EyeOuterRadius")

    # Inner bore hole
    inner = sk.addGeometry(Part.Circle(App.Vector(0, zc, 0), App.Vector(0, 0, 1), r_in), False)
    sk.addConstraint(Sketcher.Constraint("Coincident", inner, 3, arc, 3))
    cri = sk.addConstraint(Sketcher.Constraint("Radius", inner, r_in))
    sk.renameConstraint(cri, "InnerR")
    sk.setExpression("Constraints.InnerR", "Parameters.EyeInnerRadius")

    pad = body.newObject("PartDesign::Pad", "EyePad")
    pad.Profile = sk
    pad.SideType = "Symmetric"
    pad.Length = vs.EyeThickness.Value
    pad.setExpression("Length", "Parameters.EyeThickness")
    return body


def build_model() -> App.Document:
    doc = App.newDocument("EdmundsBed")
    vs = create_parameters(doc)
    plan, elev = create_master_sketches(doc, vs)

    # Assembly container
    bed = doc.addObject("App::Part", "EdmundsBed")
    bed.Label = "EdmundsBed"

    # Mattress
    mattress = make_box_body(
        doc, "Mattress",
        vs.MattressWidth.Value, vs.MattressLength.Value, vs.MattressHeight.Value,
        "Parameters.MattressWidth", "Parameters.MattressLength", "Parameters.MattressHeight",
    )
    mattress.setExpression("Placement.Base.x", "Parameters.PanelThickness")
    mattress.setExpression("Placement.Base.y", "Parameters.PanelThickness")
    mattress.setExpression("Placement.Base.z", "Parameters.BedElevation")

    # Left side panel (against wall) + Right side panel (App::Link)
    side_left = make_box_body(
        doc, "SidePanel_Left",
        vs.PanelThickness.Value, vs.MattressLength.Value, vs.PanelHeight.Value,
        "Parameters.PanelThickness", "Parameters.MattressLength", "Parameters.PanelHeight",
    )
    side_left.setExpression("Placement.Base.y", "Parameters.PanelThickness")
    side_left.setExpression("Placement.Base.z", "Parameters.BedElevation")

    side_right = doc.addObject("App::Link", "SidePanel_Right")
    side_right.Label = "SidePanel_Right"
    side_right.LinkedObject = side_left
    side_right.setExpression("Placement.Base.x", "Parameters.PanelThickness + Parameters.MattressWidth")
    side_right.setExpression("Placement.Base.y", "Parameters.PanelThickness")
    side_right.setExpression("Placement.Base.z", "Parameters.BedElevation")

    # Foot end panel + Head end panel + Tilted headrest panel
    end_foot = make_box_body(
        doc, "EndPanel_Foot",
        vs.MattressWidth.Value + 2 * vs.PanelThickness.Value, vs.PanelThickness.Value, vs.PanelHeight.Value,
        "Parameters.MattressWidth + 2 * Parameters.PanelThickness", "Parameters.PanelThickness", "Parameters.PanelHeight",
    )
    end_foot.setExpression("Placement.Base.z", "Parameters.BedElevation")

    end_head = doc.addObject("App::Link", "EndPanel_Head")
    end_head.Label = "EndPanel_Head"
    end_head.LinkedObject = end_foot
    end_head.setExpression("Placement.Base.y", "Parameters.PanelThickness + Parameters.MattressLength")
    end_head.setExpression("Placement.Base.z", "Parameters.BedElevation")

    end_headrest = doc.addObject("App::Link", "EndPanel_Headrest")
    end_headrest.Label = "EndPanel_Headrest"
    end_headrest.LinkedObject = end_foot
    end_headrest.Placement = App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(1, 0, 0), vs.HeadrestTiltDeg.Value))
    end_headrest.setExpression("Placement.Base.y", "Parameters.PanelThickness + Parameters.MattressLength + Parameters.HeadrestOffsetY")
    end_headrest.setExpression("Placement.Base.z", "Parameters.BedElevation + Parameters.HeadrestOffsetZ")
    end_headrest.setExpression("Placement.Rotation.Angle", "Parameters.HeadrestTiltDeg")

    # Two ceiling support posts on the open (right) side
    post_front = make_post_body(doc, vs)
    post_front.Label = "Post_Front"
    post_front.setExpression("Placement.Base.x", "Parameters.PanelThickness + Parameters.MattressWidth + Parameters.PanelThickness / 2")
    post_front.setExpression("Placement.Base.y", "Parameters.PanelThickness + Parameters.PostInsetFromEnd")
    post_front.setExpression("Placement.Base.z", "Parameters.BedElevation + Parameters.PanelHeight")

    post_back = doc.addObject("App::Link", "Post_Back")
    post_back.Label = "Post_Back"
    post_back.LinkedObject = post_front
    post_back.setExpression("Placement.Base.x", "Parameters.PanelThickness + Parameters.MattressWidth + Parameters.PanelThickness / 2")
    post_back.setExpression("Placement.Base.y", "Parameters.PanelThickness + Parameters.MattressLength - Parameters.PostInsetFromEnd")
    post_back.setExpression("Placement.Base.z", "Parameters.BedElevation + Parameters.PanelHeight")

    # Rope tie-down eyes: one prototype Body + two Draft LinkArrays
    eye = make_eye_body(doc, vs)
    eye.Visibility = False  # template for arrays

    side_eyes = Draft.make_ortho_array(
        eye,
        v_x=App.Vector(100, 0, 0),
        v_y=App.Vector(0, vs.EyeSpacing.Value, 0),
        v_z=App.Vector(0, 0, 100),
        n_x=1,
        n_y=vs.SideEyeCount,
        n_z=1,
        use_link=True,
    )
    side_eyes.Label = "SideEyes"
    side_eyes.setExpression("NumberY", "Parameters.SideEyeCount")
    side_eyes.setExpression("IntervalY.y", "Parameters.EyeSpacing")
    side_eyes.setExpression("Placement.Base.x", "Parameters.PanelThickness + Parameters.MattressWidth + Parameters.PanelThickness / 2")
    side_eyes.setExpression("Placement.Base.y", "Parameters.SideEyeStartY")
    side_eyes.setExpression("Placement.Base.z", "Parameters.BedElevation + Parameters.PanelHeight - Parameters.EyeEmbedDepth")

    eye_end_link = doc.addObject("App::Link", "Eye_EndTemplate")
    eye_end_link.Label = "Eye_EndTemplate"
    eye_end_link.LinkedObject = eye
    eye_end_link.Placement = App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(0, 0, 1), 90))
    eye_end_link.Visibility = False

    end_eyes = Draft.make_ortho_array(
        eye_end_link,
        v_x=App.Vector(vs.EyeSpacing.Value, 0, 0),
        v_y=App.Vector(0, 100, 0),
        v_z=App.Vector(0, 0, 100),
        n_x=vs.EndEyeCount,
        n_y=1,
        n_z=1,
        use_link=True,
    )
    end_eyes.Label = "EndEyes"
    end_eyes.setExpression("NumberX", "Parameters.EndEyeCount")
    end_eyes.setExpression("IntervalX.x", "Parameters.EyeSpacing")
    end_eyes.setExpression("Placement.Base.x", "Parameters.EndEyeStartX")
    end_eyes.setExpression("Placement.Base.y", "Parameters.PanelThickness / 2")
    end_eyes.setExpression("Placement.Base.z", "Parameters.BedElevation + Parameters.PanelHeight - Parameters.EyeEmbedDepth")

    for obj in [
        plan, elev, mattress, side_left, side_right,
        end_foot, end_head, end_headrest,
        post_front, post_back,
        eye, eye_end_link, side_eyes, end_eyes,
    ]:
        bed.addObject(obj)

    doc.recompute()
    return doc


def verify_model(doc: App.Document) -> None:
    errors = [o.Name for o in doc.Objects if o.State and "Invalid" in o.State]
    if errors:
        raise RuntimeError(f"Invalid objects after recompute: {errors}")

    solid_names = [
        "Mattress", "SidePanel_Left", "SidePanel_Right",
        "EndPanel_Foot", "EndPanel_Head", "EndPanel_Headrest",
        "Post", "Post_Back", "Eye",
    ]
    for name in solid_names:
        obj = doc.getObject(name)
        assert obj is not None, f"Missing object: {name}"
        shape = obj.Shape
        assert not shape.isNull(), f"{name} shape is null"
        assert shape.isValid(), f"{name} shape is invalid"
        assert shape.Volume > 0, f"{name} has zero volume"

    for arr_name, expected_count in [("SideEyes", 7), ("EndEyes", 5)]:
        matches = doc.getObjectsByLabel(arr_name)
        assert matches, f"Missing array: {arr_name}"
        arr = matches[0]
        assert arr.Shape.isValid(), f"{arr_name} shape is invalid"
        assert len(arr.Shape.Solids) == expected_count, (
            f"{arr_name} expected {expected_count} solids, got {len(arr.Shape.Solids)}"
        )


def test_parametric_resize(doc: App.Document) -> None:
    vs = doc.getObject("Parameters")
    orig_len = vs.MattressLength.Value
    orig_w = vs.MattressWidth.Value

    # Grow bed by +200 mm length and +150 mm width
    vs.MattressLength = orig_len + 200.0
    vs.MattressWidth = orig_w + 150.0
    doc.recompute()
    verify_model(doc)

    side_bb = doc.getObject("SidePanel_Left").Shape.BoundBox
    end_bb = doc.getObject("EndPanel_Foot").Shape.BoundBox
    head_bb = doc.getObject("EndPanel_Head").Shape.BoundBox
    assert abs(side_bb.YLength - (orig_len + 200.0)) < 0.01, f"SidePanel_Left did not resize: {side_bb.YLength}"
    assert abs(end_bb.XLength - (orig_w + 150.0 + 2 * vs.PanelThickness.Value)) < 0.01, (
        f"EndPanel_Foot did not resize: {end_bb.XLength}"
    )
    assert abs(head_bb.YMin - (vs.PanelThickness.Value + orig_len + 200.0)) < 0.01, (
        f"EndPanel_Head did not shift: {head_bb.YMin}"
    )

    # Restore nominal dimensions
    vs.MattressLength = orig_len
    vs.MattressWidth = orig_w
    doc.recompute()
    verify_model(doc)


def apply_visual_styling(doc: App.Document) -> None:
    """Apply clean woodworking colors and camera framing when running in GUI."""
    import FreeCADGui
    from PySide import QtGui

    # Hide construction sketches in the final preview
    for sk_name in ("MasterPlan", "MasterElevation"):
        sk = doc.getObject(sk_name)
        if sk and hasattr(sk, "ViewObject"):
            sk.ViewObject.Visibility = False

    colors = {
        "Mattress": (0.88, 0.87, 0.83),          # off-white fabric
        "SidePanel_Left": (0.76, 0.58, 0.38),    # warm pine/fir
        "SidePanel_Right": (0.76, 0.58, 0.38),
        "EndPanel_Foot": (0.76, 0.58, 0.38),
        "EndPanel_Head": (0.76, 0.58, 0.38),
        "EndPanel_Headrest": (0.72, 0.54, 0.35),
        "Post": (0.28, 0.30, 0.33),              # dark steel pipe
        "Post_Back": (0.28, 0.30, 0.33),
        "SideEyes": (0.55, 0.57, 0.60),          # galvanized/steel eyes
        "EndEyes": (0.55, 0.57, 0.60),
        "Eye": (0.55, 0.57, 0.60),
    }
    for name, rgb in colors.items():
        obj = doc.getObject(name) or (doc.getObjectsByLabel(name)[0] if doc.getObjectsByLabel(name) else None)
        if obj and hasattr(obj, "ViewObject") and hasattr(obj.ViewObject, "ShapeColor"):
            obj.ViewObject.ShapeColor = rgb

    gdoc = FreeCADGui.activeDocument()
    if gdoc is not None:
        view = gdoc.activeView()
        if view is not None:
            view.setCameraType("Orthographic")
            view.viewIsometric()
            view.fitAll()
            QtGui.QApplication.processEvents()


def main() -> None:
    gui_prep = "--gui-prep" in sys.argv
    doc = build_model()
    verify_model(doc)
    test_parametric_resize(doc)

    doc.saveAs(str(OUT_FCSTD))

    # Reopen saved file in a clean check when not in GUI prep
    if not gui_prep:
        reopened = App.openDocument(str(OUT_FCSTD))
        reopened.recompute()
        verify_model(reopened)
        App.closeDocument(reopened.Name)
        print(f"Built and verified {OUT_FCSTD}")
    else:
        apply_visual_styling(doc)


if __name__ == "__main__":
    main()

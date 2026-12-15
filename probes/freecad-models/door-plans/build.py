#!/usr/bin/env python3
"""Build a parametric FreeCAD 1.1.4 reference model of a 5-panel rail-and-stile door.

Source reference: /Users/Will/Documents/SketchUp/Door Plans.skp
Run headless:
    /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd probes/freecad-models/door-plans/build.py
Render GUI screenshot:
    python3 tools/freecad_probe.py --gui probes/freecad-models/door-plans/preview.png probes/freecad-models/door-plans/build.py -- --gui-preview
"""

import argparse
import math
import os
import sys
from pathlib import Path

import Draft
import FreeCAD as App
import Part
import Sketcher


OUT_DIR = Path(__file__).resolve().parent
FCSTD_PATH = OUT_DIR / "door-plans.FCStd"


def _add_rect_to_sketch(sketch, x0, y0, w_expr, h_expr, prefix, construction=False):
    """Add an axis-aligned rectangle to a Sketcher sketch driven by expression strings."""
    p0 = App.Vector(0, 0, 0)
    p1 = App.Vector(100, 0, 0)
    p2 = App.Vector(100, 100, 0)
    p3 = App.Vector(0, 100, 0)

    l0 = sketch.addGeometry(Part.LineSegment(p0, p1), construction)
    l1 = sketch.addGeometry(Part.LineSegment(p1, p2), construction)
    l2 = sketch.addGeometry(Part.LineSegment(p2, p3), construction)
    l3 = sketch.addGeometry(Part.LineSegment(p3, p0), construction)

    sketch.addConstraint(Sketcher.Constraint("Coincident", l0, 2, l1, 1))
    sketch.addConstraint(Sketcher.Constraint("Coincident", l1, 2, l2, 1))
    sketch.addConstraint(Sketcher.Constraint("Coincident", l2, 2, l3, 1))
    sketch.addConstraint(Sketcher.Constraint("Coincident", l3, 2, l0, 1))

    sketch.addConstraint(Sketcher.Constraint("Horizontal", l0))
    sketch.addConstraint(Sketcher.Constraint("Vertical", l1))
    sketch.addConstraint(Sketcher.Constraint("Horizontal", l2))
    sketch.addConstraint(Sketcher.Constraint("Vertical", l3))

    cx = sketch.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, l0, 1, 0.0))
    cy = sketch.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, l0, 1, 0.0))
    cw = sketch.addConstraint(Sketcher.Constraint("DistanceX", l0, 1, l0, 2, 100.0))
    ch = sketch.addConstraint(Sketcher.Constraint("DistanceY", l1, 1, l1, 2, 100.0))

    if isinstance(x0, str):
        sketch.setExpression(f"Constraints[{cx}]", x0)
    else:
        sketch.setDatum(cx, float(x0))
    if isinstance(y0, str):
        sketch.setExpression(f"Constraints[{cy}]", y0)
    else:
        sketch.setDatum(cy, float(y0))
    if isinstance(w_expr, str):
        sketch.setExpression(f"Constraints[{cw}]", w_expr)
    else:
        sketch.setDatum(cw, float(w_expr))
    if isinstance(h_expr, str):
        sketch.setExpression(f"Constraints[{ch}]", h_expr)
    else:
        sketch.setDatum(ch, float(h_expr))

    return (l0, l1, l2, l3)


def _create_parameters(doc):
    """Create the App::VarSet holding all driving and derived door dimensions."""
    vs = doc.addObject("App::VarSet", "Parameters")

    specs = [
        ("App::PropertyLength", "DoorWidth", "Dimensions", "Overall door width", 762.0),
        ("App::PropertyLength", "DoorHeight", "Dimensions", "Overall door height", 1981.2),
        ("App::PropertyLength", "DoorThickness", "Dimensions", "Overall stile/rail thickness", 46.3),
        ("App::PropertyLength", "StileWidth", "Frame", "Left and right stile width", 133.35),
        ("App::PropertyLength", "BottomRailHeight", "Frame", "Bottom rail height", 184.15),
        ("App::PropertyLength", "RailHeight", "Frame", "Upper and mid rail height", 133.35),
        ("App::PropertyInteger", "PanelCount", "Panels", "Number of stacked panels", 5),
        ("App::PropertyLength", "PanelThickness", "Panels", "Floating panel thickness", 19.05),
        ("App::PropertyLength", "MoldingThickness", "Molding", "Beveled 45 molding depth", 9.5),
        ("App::PropertyLength", "MoldingWidth", "Molding", "Beveled 45 molding face width", 12.7),
        ("App::PropertyLength", "MoldingChamfer", "Molding", "45-degree bevel size", 9.0),
        ("App::PropertyLength", "OpeningWidth", "Derived", "Clear width between stiles", 495.3),
        ("App::PropertyLength", "PanelHeight", "Derived", "Clear height per panel", 226.06),
        ("App::PropertyLength", "PanelPitch", "Derived", "Vertical pitch between panels", 359.41),
        ("App::PropertyLength", "PanelY", "Derived", "Y offset of panel back face", 17.75),
    ]
    for ptype, name, group, tip, val in specs:
        vs.addProperty(ptype, name, group, tip)
        setattr(vs, name, val)

    vs.setExpression("OpeningWidth", "DoorWidth - 2 * StileWidth")
    vs.setExpression("PanelHeight", "(DoorHeight - BottomRailHeight - PanelCount * RailHeight) / PanelCount")
    vs.setExpression("PanelPitch", "PanelHeight + RailHeight")
    vs.setExpression("PanelY", "DoorThickness - MoldingThickness - PanelThickness")
    return vs


def _create_master_elevation(doc):
    """Create a master XZ elevation Sketcher layout driven by Parameters."""
    sk = doc.addObject("Sketcher::SketchObject", "MasterElevation")
    sk.Placement = App.Placement(
        App.Vector(0, 0, 0),
        App.Rotation(App.Vector(1, 0, 0), 90),
    )

    # Outer door boundary
    _add_rect_to_sketch(
        sk,
        0.0,
        0.0,
        "Parameters.DoorWidth",
        "Parameters.DoorHeight",
        "DoorOutline",
    )
    # Left stile inner line / opening reference (bottom panel opening)
    _add_rect_to_sketch(
        sk,
        "Parameters.StileWidth",
        "Parameters.BottomRailHeight",
        "Parameters.OpeningWidth",
        "Parameters.PanelHeight",
        "FirstPanelOpening",
    )
    # Bottom rail reference
    _add_rect_to_sketch(
        sk,
        "Parameters.StileWidth",
        0.0,
        "Parameters.OpeningWidth",
        "Parameters.BottomRailHeight",
        "BottomRailRef",
        construction=True,
    )
    # First mid rail reference
    _add_rect_to_sketch(
        sk,
        "Parameters.StileWidth",
        "Parameters.BottomRailHeight + Parameters.PanelHeight",
        "Parameters.OpeningWidth",
        "Parameters.RailHeight",
        "FirstRailRef",
        construction=True,
    )
    return sk


def _create_box_body(doc, name, w_expr, d_expr, h_expr, placement_exprs):
    """Create a PartDesign::Body with an XY rectangle sketch padded along +Z."""
    body = doc.addObject("PartDesign::Body", name)
    sk = body.newObject("Sketcher::SketchObject", f"{name}Sketch")
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[3], "")]  # XY_Plane
    sk.MapMode = "FlatFace"
    _add_rect_to_sketch(sk, 0.0, 0.0, w_expr, d_expr, name)

    pad = body.newObject("PartDesign::Pad", f"{name}Pad")
    pad.Profile = sk
    pad.setExpression("Length", h_expr)

    for axis, expr in placement_exprs.items():
        body.setExpression(f"Placement.Base.{axis}", expr)
    return body


def _create_molding_body(doc):
    """Create the 45-degree beveled panel molding as a PartDesign::Body (Sketch + Pad + Chamfer)."""
    body = doc.addObject("PartDesign::Body", "PanelMolding")
    sk = body.newObject("Sketcher::SketchObject", "PanelMoldingSketch")
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[4], "")]  # XZ_Plane
    sk.MapMode = "FlatFace"

    # Outer rectangle (OpeningWidth x PanelHeight) and inner cutout inset by MoldingWidth
    _add_rect_to_sketch(
        sk,
        0.0,
        0.0,
        "Parameters.OpeningWidth",
        "Parameters.PanelHeight",
        "Outer",
    )
    _add_rect_to_sketch(
        sk,
        "Parameters.MoldingWidth",
        "Parameters.MoldingWidth",
        "Parameters.OpeningWidth - 2 * Parameters.MoldingWidth",
        "Parameters.PanelHeight - 2 * Parameters.MoldingWidth",
        "Inner",
    )

    pad = body.newObject("PartDesign::Pad", "PanelMoldingPad")
    pad.Profile = sk
    pad.Reversed = True  # XZ_Plane normal is -Y; Reversed pads along +Y
    pad.setExpression("Length", "Parameters.MoldingThickness")

    doc.recompute()

    # Select the 4 inner front edges (at Y = MoldingThickness, inside the outer boundary)
    tol = 0.05
    front_y = float(doc.Parameters.MoldingThickness)
    ow = float(doc.Parameters.OpeningWidth)
    ph = float(doc.Parameters.PanelHeight)
    inner_front_edges = []
    for idx, edge in enumerate(pad.Shape.Edges, start=1):
        c = edge.CenterOfMass
        if abs(c.y - front_y) < tol and tol < c.x < ow - tol and tol < c.z < ph - tol:
            inner_front_edges.append(f"Edge{idx}")

    if len(inner_front_edges) != 4:
        raise RuntimeError(f"Expected 4 inner front edges for molding chamfer, got {inner_front_edges}")

    chamfer = body.newObject("PartDesign::Chamfer", "MoldingBevel45")
    chamfer.Base = (pad, inner_front_edges)
    chamfer.ChamferType = "Equal distance"
    chamfer.setExpression("Size", "Parameters.MoldingChamfer")

    body.setExpression("Placement.Base.x", "Parameters.StileWidth")
    body.setExpression("Placement.Base.y", "Parameters.DoorThickness - Parameters.MoldingThickness")
    body.setExpression("Placement.Base.z", "Parameters.BottomRailHeight")
    return body


def _make_z_array(doc, base_obj, name):
    """Create a Draft LinkArray along Z for repeated rails, panels, or moldings."""
    arr = Draft.make_ortho_array(
        base_obj,
        v_x=App.Vector(100, 0, 0),
        v_y=App.Vector(0, 100, 0),
        v_z=App.Vector(0, 0, float(doc.Parameters.PanelPitch)),
        n_x=1,
        n_y=1,
        n_z=int(doc.Parameters.PanelCount),
        use_link=True,
    )
    arr.Label = name
    arr.setExpression("NumberZ", "Parameters.PanelCount")
    arr.setExpression("IntervalZ.z", "Parameters.PanelPitch")
    return arr


def _apply_colours(objs_and_colours):
    """Apply subtle woodworking diffuse colours when GUI ViewObject is available."""
    for obj, rgb in objs_and_colours:
        vo = getattr(obj, "ViewObject", None)
        if vo is not None and hasattr(vo, "ShapeColor"):
            vo.ShapeColor = rgb


def build_model(doc):
    """Build the full parametric 5-panel door in the given FreeCAD document."""
    _create_parameters(doc)
    master = _create_master_elevation(doc)

    # Unique PartDesign bodies
    left_stile = _create_box_body(
        doc,
        "LeftStile",
        "Parameters.StileWidth",
        "Parameters.DoorThickness",
        "Parameters.DoorHeight",
        {},
    )
    right_stile = doc.addObject("App::Link", "RightStile")
    right_stile.LinkedObject = left_stile
    right_stile.setExpression("Placement.Base.x", "Parameters.DoorWidth - Parameters.StileWidth")

    bottom_rail = _create_box_body(
        doc,
        "BottomRail",
        "Parameters.OpeningWidth",
        "Parameters.DoorThickness",
        "Parameters.BottomRailHeight",
        {"x": "Parameters.StileWidth"},
    )

    rail = _create_box_body(
        doc,
        "Rail",
        "Parameters.OpeningWidth",
        "Parameters.DoorThickness",
        "Parameters.RailHeight",
        {
            "x": "Parameters.StileWidth",
            "z": "Parameters.BottomRailHeight + Parameters.PanelHeight",
        },
    )

    panel = _create_box_body(
        doc,
        "Panel",
        "Parameters.OpeningWidth",
        "Parameters.PanelThickness",
        "Parameters.PanelHeight",
        {
            "x": "Parameters.StileWidth",
            "y": "Parameters.PanelY",
            "z": "Parameters.BottomRailHeight",
        },
    )

    molding = _create_molding_body(doc)

    doc.recompute()

    rails_arr = _make_z_array(doc, rail, "Rails")
    panels_arr = _make_z_array(doc, panel, "Panels")
    moldings_arr = _make_z_array(doc, molding, "PanelMoldings")

    assembly = doc.addObject("App::Part", "DoorAssembly")
    assembly.Group = [
        master,
        left_stile,
        right_stile,
        bottom_rail,
        rails_arr,
        panels_arr,
        moldings_arr,
    ]

    doc.recompute()

    _apply_colours([
        (left_stile, (0.72, 0.54, 0.36)),
        (right_stile, (0.72, 0.54, 0.36)),
        (bottom_rail, (0.72, 0.54, 0.36)),
        (rail, (0.72, 0.54, 0.36)),
        (rails_arr, (0.72, 0.54, 0.36)),
        (panel, (0.82, 0.67, 0.49)),
        (panels_arr, (0.82, 0.67, 0.49)),
        (molding, (0.62, 0.44, 0.28)),
        (moldings_arr, (0.62, 0.44, 0.28)),
    ])
    return assembly


def verify_model(doc):
    """Verify zero recompute errors, solid validity, bounding box, and parametric updates."""
    doc.recompute()
    errors = [o.Name for o in doc.Objects if o.State and "Invalid" in o.State]
    if errors:
        raise RuntimeError(f"Objects in invalid state after recompute: {errors}")

    solid_labels = ["LeftStile", "RightStile", "BottomRail", "Rail", "Panel", "PanelMolding", "Rails", "Panels", "PanelMoldings"]
    for label in solid_labels:
        objs = doc.getObjectsByLabel(label)
        if not objs:
            raise RuntimeError(f"Missing object with label {label}")
        obj = objs[0]
        shape = Part.getShape(obj)
        if shape.isNull() or not shape.isValid():
            raise RuntimeError(f"Invalid or null shape on {label} ({obj.Name})")

    bb = Part.getShape(doc.DoorAssembly).BoundBox
    expected = (762.0, 46.3, 1981.2)
    actual = (bb.XLength, bb.YLength, bb.ZLength)
    for a, e, axis in zip(actual, expected, ("X", "Y", "Z")):
        if abs(a - e) > 0.2:
            raise RuntimeError(f"Unexpected {axis} extent: {a:.2f} mm != {e:.2f} mm")

    # Parametricity check: widen door by +100 mm and raise height by +150 mm, recompute, verify, then restore
    orig_w = float(doc.Parameters.DoorWidth)
    orig_h = float(doc.Parameters.DoorHeight)
    doc.Parameters.DoorWidth = orig_w + 100.0
    doc.Parameters.DoorHeight = orig_h + 150.0
    doc.recompute()

    bb_mod = Part.getShape(doc.DoorAssembly).BoundBox
    if abs(bb_mod.XLength - (orig_w + 100.0)) > 0.2 or abs(bb_mod.ZLength - (orig_h + 150.0)) > 0.2:
        raise RuntimeError(f"Parametric resize failed: {bb_mod.XLength:.2f} x {bb_mod.ZLength:.2f}")
    panels_obj = doc.getObjectsByLabel("Panels")[0]
    moldings_obj = doc.getObjectsByLabel("PanelMoldings")[0]
    if abs(Part.getShape(panels_obj).BoundBox.XLength - (495.3 + 100.0)) > 0.2:
        raise RuntimeError(f"Panels did not widen parametrically: {Part.getShape(panels_obj).BoundBox.XLength:.2f}")
    if not Part.getShape(moldings_obj).isValid():
        raise RuntimeError("PanelMoldings became invalid after parametric resize")

    # Restore nominal dimensions
    doc.Parameters.DoorWidth = orig_w
    doc.Parameters.DoorHeight = orig_h
    doc.recompute()


def setup_gui_view(doc):
    """Configure an orthographic front-isometric camera for preview.png."""
    import FreeCADGui as Gui
    from PySide6 import QtWidgets

    Gui.ActiveDocument = Gui.getDocument(doc.Name)
    doc.MasterElevation.ViewObject.Visibility = False
    view = Gui.ActiveDocument.activeView()
    view.setCameraType("Orthographic")
    view.viewIsometric()
    view.fitAll()
    QtWidgets.QApplication.processEvents()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gui-preview", action="store_true", help="Set up GUI camera without overwriting FCStd")
    args = ap.parse_args()

    doc = App.newDocument("DoorPlans")
    build_model(doc)
    verify_model(doc)

    if args.gui_preview:
        setup_gui_view(doc)
    else:
        doc.saveAs(str(FCSTD_PATH))
        print(f"Saved {FCSTD_PATH} ({FCSTD_PATH.stat().st_size} bytes)")
        bb = Part.getShape(doc.DoorAssembly).BoundBox
        print(f"Verified DoorAssembly: {bb.XLength:.1f} x {bb.YLength:.1f} x {bb.ZLength:.1f} mm, all solids valid.")


if __name__ == "__main__":
    main()

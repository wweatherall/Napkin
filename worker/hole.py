"""Hole (T311, H414): one click places FreeCAD's own PartDesign::Hole on a board's face, with wood-screw presets.

The op names the face by geometry (`{body, normal, point}`, A03, G08) and the centre in model mm on it. In the
board's Body it adds a placed sketch (`MapMode = Deactivated`, like every Napkin sketch) holding one
`Part.Point` and a `PartDesign::Hole` on it: FreeCAD drills along minus the sketch normal, so the hole goes
square into the face, sloped faces too. `ThreadType = None` with `HoleCutCustomValues = True` carries the
diameter and the head cut as plain numbers, which covers wood screws (FreeCAD has no table for them) and metric
alike; machine standards and threads are a later job. `ModelThread` stays False (a modelled thread costs 0.6 to
1.6 s a hole, probes/H399-hole.py); Properties can turn it on.
A blind hole has a flat bottom (`DrillPoint = Flat`), as a Forstner or brad-point bit leaves it and as the draft
draws it. A through hole is `ThroughAll`, so it stays through when the board gets thicker.
A linked copy's hole goes into its definition (every copy follows), a mirror's into its source, as Push/Pull's
cuts do (`edit_frame`); the Hole goes in before trailing fillets and chamfers, which are put back on top (H394).
A centre off the face, or a hole that removes nothing, is refused saying why (G10).
FreeCAD's custom countersink: the cone runs from `cut_diameter` at the face down to the hole's diameter at
`cut_angle` (included); `HoleCutDepth` is FreeCAD's own and not set. A counterbore is a step `cut_diameter` wide
and `cut_depth` deep (probes/H414-hole-cuts)."""
import math

import FreeCAD as App
import Part

from board_kinds import row_kind
from common import OpError, PICK_TOL, TOL, V, add_props, board_label, rotation_from, unit, vec
from naming import set_label

# Wood-screw presets (William, 2026-12-09), defined once here and sent to the window in `hello` (`holes`, C06).
# Flat-head wood screws, ASME B18.6.1: an 82 degree head (the US standard for these). Clearance is the usual
# shank clearance drill: #6 9/64", #8 11/64", #10 3/16", #12 7/32"; head is the flat head's nominal diameter
# (#8: 0.292-0.332" in makers' drawings of B18.6.1 screws, so 8.1 mm takes it). Inches to mm, to 0.1 mm.
# Sources: https://amesweb.info/Fasteners/Screws/Flat-Head-Wood-Screws.aspx,
# https://ns2.engineersedge.com/hardware/ansi_wood_screws_per_ansi_b1861__14855.htm
HOLE_PRESETS = {
    "screws": [
        {"name": "#6", "clearance": 3.6, "head": 6.6},
        {"name": "#8", "clearance": 4.4, "head": 8.1},
        {"name": "#10", "clearance": 4.8, "head": 9.5},
        {"name": "#12", "clearance": 5.6, "head": 10.8},
    ],
    "angles": [82.0, 90.0],             # 82: US flat-head wood screws; 90: metric countersunk screws
    "counterbore_depth": 6.0,           # mm: a screw head sunk below a 3/8" (10 mm) plug's seat; editable in Properties
    "custom_diameter": 6.0,             # mm: Custom's plain hole until one is typed
    "blind_depth": 20.0,                # mm: Blind's depth until one is typed
    "default": "#8",
}

CUT_TYPES = {"plain": "None", "countersink": "Countersink", "counterbore": "Counterbore"}

CONTRACTS = [{
    "type": "hole",
    "fields": {
        "face": {"required": True, "kind": "FaceRef", "description": "The board face the hole goes into."},
        "center": {"required": True, "kind": "Point", "description": "The hole's centre, model mm, on that face."},
        "diameter": {"required": True, "kind": "number", "min": 0.001},
        "depth_type": {"required": False, "kind": "string", "choices": ["through", "blind"], "default": "through"},
        "depth": {"required": False, "kind": "number", "min": 0.001, "description": "blind: the hole's depth from the face."},
        "cut_type": {"required": False, "kind": "string", "choices": ["plain", "countersink", "counterbore"], "default": "plain"},
        "cut_diameter": {"required": False, "kind": "number", "min": 0.001,
                         "description": "countersink or counterbore: its diameter at the face (wider than the hole)."},
        "cut_depth": {"required": False, "kind": "number", "min": 0.001, "description": "counterbore: the step's depth."},
        "cut_angle": {"required": False, "kind": "number", "min": 1, "max": 179,
                      "description": "countersink: the cone's included angle in degrees."},
        "preset": {"required": False, "kind": "string", "description": "The strip's name for it (#8), or empty."},
    },
    "refers_to": ["face.body"],
    "creates": ["id"],
    "tool": "viewport/tools/hole_tool.gd",
}]


def _mm(x):
    return f"{x:.2f}".rstrip("0").rstrip(".")


def hole_label(op):
    """`Screw hole #8` for a preset, else `Hole 6 mm` (G14)."""
    preset = str(op.get("preset") or "")
    return f"Screw hole {preset}" if preset and preset != "Custom" else f"Hole {_mm(float(op['diameter']))} mm"


def hole_spec(op):
    """The op's numbers checked against each other (G10): what FreeCAD is given."""
    d = float(op["diameter"])
    blind = op.get("depth_type", "through") == "blind"
    depth = float(op.get("depth") or 0.0)
    if blind and depth <= TOL:
        raise OpError("a blind hole needs a depth")
    cut = op.get("cut_type", "plain")
    if cut not in CUT_TYPES:
        raise OpError(f"no hole cut called '{cut}'")
    cut_d = float(op.get("cut_diameter") or 0.0)
    cut_depth = float(op.get("cut_depth") or 0.0)
    angle = float(op.get("cut_angle") or 90.0)
    if cut != "plain" and cut_d <= d + TOL:
        raise OpError(f"the {cut}'s diameter ({_mm(cut_d)} mm) must be wider than the hole ({_mm(d)} mm)")
    if cut == "counterbore" and cut_depth <= TOL:
        raise OpError("a counterbore needs a depth")
    if cut == "countersink":
        cone = (cut_d - d) / 2.0 / math.tan(math.radians(angle) / 2.0)
        cut_depth = cone
    if blind and cut != "plain" and cut_depth >= depth - TOL:
        raise OpError(f"the {cut} ({_mm(cut_depth)} mm deep) is as deep as the hole ({_mm(depth)} mm)")
    return {"d": d, "blind": blind, "depth": depth, "cut": cut, "cut_d": cut_d, "cut_depth": cut_depth, "angle": angle}


class HoleActions:
    def op_hole(self, op):
        """One placed point sketch and one PartDesign::Hole in the face's board (T311): see the module docstring."""
        spec = hole_spec(op)
        ref = op["face"]
        board = self.body(ref["body"])
        bid = board.BodyId
        label = board_label(bid)
        _, face, wanted = self.resolve_face(ref)
        center = vec(op["center"])
        if face.distToShape(Part.Vertex(center))[0] > PICK_TOL:
            raise OpError(f"the hole's centre isn't on that face of {label}", about=[bid])
        u0, u1, v0, v1 = face.ParameterRange
        n = unit(face.normalAt((u0 + u1) / 2, (v0 + v1) / 2))
        if n.dot(wanted) < 0:
            n = n * -1
        center = center - n * (center - face.Surface.Position).dot(n)       # exactly on the face (H350)
        c, fr = self.edit_frame(board)
        if c.Tip is None or c.Tip.Shape.isNull():
            raise OpError(f"{label} has no solid yet", about=[bid])
        pre_tip, dressups = self.trailing_dressups(c)
        captured = None
        if dressups and pre_tip is not None:
            captured = self.capture_dressup_stack(dressups)
            c.Tip = pre_tip
            self.doc.recompute()
        lp = c.Tip if row_kind(getattr(c, "Tip", None)) == "linear" else None
        if lp is not None:                       # a row's host: the hole goes in before the pattern, so every copy has it
            c.Tip = lp.BaseFeature
        before = c.Tip.Shape.copy()
        name = hole_label(op)
        local_c = fr.pt(center)
        local_n = unit(fr.dir(n))
        x = V(1, 0, 0) if abs(local_n.z) < 0.9 else V(0, 1, 0)
        x = unit(x - local_n * x.dot(local_n))
        sk = c.newObject("Sketcher::SketchObject", "Sketch")
        set_label(sk, f"{name} sketch")
        sk.Placement = App.Placement(local_c, rotation_from(x, local_n.cross(x), local_n))
        sk.addGeometry(Part.Point(V(0, 0, 0)), False)
        sk.Visibility = False
        h = c.newObject("PartDesign::Hole", "Hole")
        set_label(h, name)
        h.Profile = sk
        h.ThreadType = "None"
        h.ModelThread = False
        h.Threaded = False
        h.Diameter = spec["d"]
        if spec["blind"]:
            h.DepthType = "Dimension"
            h.Depth = spec["depth"]
            h.DrillPoint = "Flat"
        else:
            h.DepthType = "ThroughAll"
        h.HoleCutType = CUT_TYPES[spec["cut"]]
        h.HoleCutCustomValues = True
        if spec["cut"] != "plain":
            h.HoleCutDiameter = spec["cut_d"]
            h.HoleCutCountersinkAngle = spec["angle"]
        if spec["cut"] == "counterbore":
            h.HoleCutDepth = spec["cut_depth"]
        h.Refine = True
        add_props(h, SSOp=op["id"], SSOps=op["id"])
        if lp is not None:
            if lp.BaseFeature is not None:
                lp.BaseFeature.Visibility = False
            lp.BaseFeature = h
            h.Visibility = False
            c.Tip = lp
            lp.Visibility = True
        else:
            self.set_tip(c, h)
        self.doc.recompute()
        if not h.isValid() or h.Shape.isNull() or not h.Shape.Solids:
            status = getattr(h, "getStatusString", lambda: "")()
            detail = f" ({status})" if status and status != "Valid" else ""
            raise OpError(f"FreeCAD couldn't drill {name} in {label}{detail}", about=[bid])
        if before.Volume - h.Shape.Volume < 1e-6:
            raise OpError(f"{name} misses {label}: it would remove nothing", about=[bid])
        if captured:
            self.replay_dressup_stack(c, bid, captured, face_shift=None)
        changed = [bid]
        if c is not board:
            import plane_fit
            changed.extend(b for b in plane_fit.family_bodies(self, board) if b not in changed)
        return changed

"""A board made into its own mirror image, feature by feature (Make unique on a mirrored copy, I28).

A FreeCAD placement can't mirror, so the board stays what it was with x negated in its own frame, and its placement puts
that where the mirror image stood. No drawing is redrawn: a sketch is turned over where its mirror image would be (`TURN`:
its x and y stay the drawing's, its normal points the other way) and its Pad or Pocket pushes the other way, so every
dimension and constraint stays. Edge features find their edges again by geometry (A03)."""
import re

import FreeCAD as App
import Part
from board_kinds import is_board_container
from common import OpError, TOL, exact_box
from links import LinkActions

FLIP = App.Matrix(-1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)     # the board's frame: x negated
TURN = App.Matrix(1, 0, 0, 0, 0, 1, 0, 0, 0, 0, -1, 0, 0, 0, 0, 1)     # a drawing's frame: its normal negated
BY_EDGES = ("Base", "Spine", "Profile", "Sections")                     # properties that can name edges or faces


def reflection(base, normal):
    """The matrix that mirrors across a plane."""
    n = App.Vector(normal).normalize()
    m, a, d = App.Matrix(), (n.x, n.y, n.z), 2 * App.Vector(base).dot(n)
    rows = [[float(i == j) - 2 * a[i] * a[j] for j in range(3)] + [d * a[i]] for i in range(3)]
    return App.Matrix(*rows[0], *rows[1], *rows[2], 0, 0, 0, 1)


def flipped_shape(shape):
    return shape.mirror(App.Vector(), App.Vector(1, 0, 0))


def _alike(want, got):
    """Whether two solids stand in the same place (their size, middle and box: a check after every feature)."""
    if got is None or got.isNull() or not got.Solids or not want.Solids:
        return False
    box, other = exact_box(want), exact_box(got)
    boxes = max(abs(getattr(box, k) - getattr(other, k))
                for k in ("XMin", "YMin", "ZMin", "XMax", "YMax", "ZMax"))
    # FreeCAD adds up a B-spline solid (an egg, a scaled loft) only roughly, from where each surface starts
    rough = 1e-3 * box.DiagonalLength if any(isinstance(f.Surface, Part.BSplineSurface) for f in want.Faces) else 0.0
    return (boxes < TOL and abs(want.Volume - got.Volume) <= max(0.001, 1e-7 * want.Volume)
            and (want.CenterOfGravity - got.CenterOfGravity).Length < max(TOL, rough))


def _refind(old, new, names):
    """The edges and faces of `new` that are the mirror images of `old`'s `names`."""
    def key(e):
        return (e.valueAt((e.FirstParameter + e.LastParameter) / 2), e.Length) if e.ShapeType == "Edge" else (
            e.CenterOfMass, e.Area)

    out = []
    for name in names:
        if not name:
            out.append(name)
            continue
        middle, size = key(old.getElement(name))
        middle = FLIP.multVec(middle)
        kind = "Edge" if old.getElement(name).ShapeType == "Edge" else "Face"
        found = next((i for i, e in enumerate(getattr(new, kind + "s"), 1) if (key(e)[0] - middle).Length < TOL
                      and abs(key(e)[1] - size) <= max(TOL, 1e-6 * size)), None)
        if found is None:
            return None
        out.append(f"{kind}{found}")
    return out


def _free_placement(obj):
    for path, _ in list(obj.ExpressionEngine):
        if path.lstrip(".").startswith("Placement"):
            obj.setExpression(path, None)


def _drills(sketch):
    """A screw hole's drawing: a point at its own origin. It faces out of the board, mirrored too (hole.py relies on it)."""
    return any(o.TypeId == "PartDesign::Hole" for o in sketch.InList) and all(
        abs(g.X) < TOL for g in sketch.Geometry if g.TypeId == "Part::GeomPoint")


def _turn_over(old, new):
    """Everything about a feature that doesn't depend on the shape before it."""
    kind = old.TypeId.split("::")[1]
    if kind in ("SketchObject", "Plane", "Line"):
        _free_placement(new)
        new.MapMode = "Deactivated"
        # a line's own direction is its z, which must be the mirror image, not turned round
        keeps_z = kind == "Line" or kind == "SketchObject" and _drills(old)
        new.Placement = App.Placement(FLIP * old.Placement.toMatrix() * (FLIP if keeps_z else TURN))
    elif kind == "AdditiveEllipsoid":                    # an egg is its own mirror image: only its middle moves
        new.Placement = App.Placement(FLIP.multVec(old.Placement.Base), old.Placement.Rotation)
    elif kind == "SubShapeBinder" and all(o in old.getParentGeoFeatureGroup().Group for o, _ in old.Support):
        pass                                             # a scaled sweep's path: its own drawings are turned over
    elif kind == "SubShapeBinder":
        plane = old.Shape.findPlane()
        if plane is None:
            return False
        shape = old.Shape.copy()
        over = App.Placement(FLIP * reflection(plane.Position, plane.Axis))
        new.BindMode = "Detached"
        new.Shape = shape
        new.Placement = over.multiply(old.Placement)
    elif kind in ("LinearPattern", "PolarPattern"):
        ref = (old.Direction if kind == "LinearPattern" else old.Axis) or (None, [""])
        by_line = ref[0] is not None and ref[0].TypeId == "PartDesign::Line"
        normal = "N_Axis" in "".join(ref[1])
        along = not by_line and (normal or "X_Axis" in "".join(ref[1]) or getattr(ref[0], "Role", "") == "X_Axis")
        if along if kind == "LinearPattern" else not normal:
            new.Reversed = not old.Reversed
    elif kind in ("Pad", "Pocket") and getattr(old, "UseCustomVector", False):
        new.UseCustomVector = True
        new.AlongSketchNormal = bool(getattr(old, "AlongSketchNormal", False))
        new.Direction = FLIP.multVec(old.Direction)
        new.Reversed = old.Reversed
    elif hasattr(old, "Reversed") and not (kind == "Hole" and _drills(old.Profile[0])):
        new.Reversed = not old.Reversed
    if hasattr(old, "SSStopOrigin"):                     # a stopped chamfer's edge, for a later change of its ends
        new.SSStopOrigin = FLIP.multVec(old.SSStopOrigin)
        new.SSStopDirection = FLIP.multVec(old.SSStopDirection)
    if hasattr(old, "Binormal"):
        new.Binormal = FLIP.multVec(old.Binormal)
    return True


def _name_edges(old, new):
    """Point an edge feature at the mirror images of its edges and faces."""
    for prop in BY_EDGES:
        was, now = getattr(old, prop, None), getattr(new, prop, None)
        if not (isinstance(was, tuple) and len(was) == 2 and any(was[1])) or not was[0].isDerivedFrom("PartDesign::Feature"):
            continue
        names = _refind(was[0].Shape, now[0].Shape, was[1])
        if names is None:
            return False
        setattr(new, prop, (now[0], names))
    return True


def let_go(board):
    """Every tie of a copy to another board becomes a plain place or size: what it follows is on the other side."""
    if getattr(board, "AttachmentSupport", None):
        board.AttachmentSupport = None
        board.MapMode = "Deactivated"
    _free_placement(board)
    if getattr(board, "SSTies", ""):
        board.SSTies = ""
    if getattr(board, "SSSits", ""):
        board.SSSits, board.Sunk = "", 0.0
    own = {o.Name for o in board.Group}
    for feat in board.Group:
        for path, text in list(feat.ExpressionEngine):
            others = {n for n in re.findall(r"[A-Za-z_]\w*", text) if board.Document.getObject(n) is not None} - own
            if others:
                feat.setExpression(path, None)           # the property keeps its last value
        if getattr(feat, "SSTiedBoard", ""):
            LinkActions.break_length_link(feat, feat.Length.Value)
        for end in ("SSStopStartFace", "SSStopEndFace"):
            if getattr(feat, end, ""):
                setattr(feat, end, "")


def flip_board(old, new):
    """Make the Body `new`, a fresh copy of `old`, the mirror image of `old` in its own frame. Raises OpError naming the
    first feature that has none."""
    doc = new.Document
    if old.BaseFeature is not None:
        _flip_input(old.BaseFeature, new.BaseFeature, new, "BaseFeature")
    pairs = [(a, b) for a, b in zip(old.Group, new.Group) if a.TypeId != "PartDesign::FeatureBase"]
    stuck = next((a for a, b in pairs if a.TypeId != b.TypeId or not _turn_over(a, b)), None)
    for a, b in pairs if stuck is None else ():
        for tool, copy in zip(getattr(a, "Group", ()), getattr(b, "Group", ())):       # a Boolean's own Bodies
            _flip_input(tool, copy, b, "Group")
    doc.recompute()
    for a, b in pairs if stuck is None else ():
        if not a.isDerivedFrom("PartDesign::Feature") or a.Shape.isNull() or not a.Shape.Solids:
            continue
        if not _name_edges(a, b):
            stuck = a
            break
        want = flipped_shape(a.Shape)
        for change in (None, _other_side, _as_numbers):
            if change is None or change(a, b):
                doc.recompute()
            if _alike(want, b.Shape):
                break
        else:
            stuck = a
            break
    if stuck is not None:
        raise OpError(f"FreeCAD can't mirror its '{stuck.Label}'")


def _other_side(old, new):
    """An uneven chamfer measures from whichever face FreeCAD puts first, which can change."""
    if not hasattr(old, "FlipDirection"):
        return False
    new.FlipDirection = not old.FlipDirection
    return True


def _as_numbers(old, new):
    """A size worked out from positions reads them mirrored: it keeps its number instead."""
    paths = [path for path, _ in new.ExpressionEngine]
    for path in paths:
        new.setExpression(path, None)
        name = path.lstrip(".")
        if hasattr(old, name):
            setattr(new, name, getattr(old, name))
    return bool(paths)


def _flip_input(old, new, user, prop):
    """Mirror something a board is built from: a board, a Part boolean of boards, or a cutter. A cutter is another board,
    so its shape is kept and stops following it."""
    if new.TypeId == "Part::Feature":                    # a cutter's shape, kept by move.py `_keep_trims`
        new.Shape = flipped_shape(Part.getShape(old))
        return
    if is_board_container(old) and old.TypeId == "PartDesign::Body":
        flip_board(old, new)
        _free_placement(new)
        new.Placement = App.Placement(FLIP * old.Placement.toMatrix() * FLIP)
        return
    if old.TypeId == "Part::Scale":                      # the shape before scaling, turned over; the factors stay
        if old.Base.TypeId == "PartDesign::Body":
            flip_board(old.Base, new.Base)
        else:
            _flip_input(old.Base, new.Base, new, "Base")
        at = user.Group[0].Placement                     # where the scaled shape stands in its board (scale_base.py)
        user.Group[0].Placement = App.Placement(FLIP.multVec(at.Base), at.Rotation)
        return
    if old.TypeId in ("Part::Cut", "Part::Fuse"):
        _flip_input(old.Base, new.Base, new, "Base")
        _flip_input(old.Tool, new.Tool, new, "Tool")
        return
    kept = user.Document.addObject("Part::Feature", "KeptCutter")
    kept.Label, kept.Shape, kept.Visibility = f"{old.Label} (kept)", flipped_shape(Part.getShape(old)), False
    if prop == "Group":                                  # the tool of a Boolean inside the board: a mitre
        user.setObjects([kept])
        if hasattr(user, "SSMitre"):
            user.SSMitre = ""
    else:
        setattr(user, prop, kept)

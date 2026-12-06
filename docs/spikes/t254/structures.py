"""Native objects for the H314 replay and comparison fixtures."""
from copy import deepcopy
from dataclasses import dataclass
import json
import os
from pathlib import Path
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import FreeCAD as App
import Part
import Sketcher

HERE = Path(os.environ["NAPKIN_STRUCTURE_SOURCE"])
ROOT = HERE.parents[2]
OUT = Path(os.environ["NAPKIN_STRUCTURE_OUT"])
sys.path[:0] = [str(ROOT / "worker"), str(HERE.parent / "t168")]
# Reuse H229's Draft station, world shape, and bounding box helpers.
os.environ.setdefault("NAPKIN_ARRAY_TRIAL_SOURCE", str(HERE.parent / "t168"))
from rows import Draft, V, bounds, placed, points, solids
from model import Model
from session import Session

ORIGINALS = {
    "Today": ROOT / "04_Napkin_Drawings/morror array holes.FCStd",
    "William": ROOT / "04_Napkin_Drawings/array example from free cadi.FCStd",
}


def journal():
    with ZipFile(ORIGINALS["Today"]) as archive:
        xml = ET.fromstring(archive.read("Document.xml"))
    item = xml.find("./Properties/Property[@name='Meta']/Map/Item[@key='NapkinJournal']")
    return json.loads(item.get("value"))


@dataclass(frozen=True)
class Replay:
    """Interpret the exact saved op sequence, including the drawing on copy 2."""

    origin: object
    step: object
    count: int
    radius: float
    height: float
    offset: object
    piece_radius: float
    piece_height: float
    lines: tuple

    @classmethod
    def read(cls):
        ops = journal()["ops"]
        assert [op["type"] for op in ops] == ["guide"] * 5 + [
            "circle", "new_board", "move", "move", "circle", "new_board", "line", "line", "line",
        ]
        circle, base, move, row, small, pull, *lines = ops[5:]
        assert row["copy"] and not row["divide"] and not move["copy"]
        assert move["targets"] == row["targets"] == [base["body"]]
        assert base["target"]["rect"] == circle["id"] and pull["target"]["rect"] == small["id"]
        assert pull["share_piece"] and pull["group"]
        face = small["plane"]["on"]
        station = row["new_ids"].index(face["body"]) + 1
        assert face["normal"] == circle["plane"]["normal"] == [0, 0, 1]
        origin = V(*circle["plane"]["origin"]) + V(*move["vector"])
        step = V(*row["vector"])
        offset = V(*face["point"]) - origin - step * station
        assert offset.z == base["distance"]
        assert all(op["plane"]["normal"] == [0, 0, 1] for op in lines)
        return cls(origin, step, row["count"] + 1, circle["radius"], base["distance"], offset,
                   small["radius"], pull["distance"],
                   tuple((V(*op["plane"]["origin"]), V(*op["end"])) for op in lines))


def sketch(owner, name, label, origin=None):
    if isinstance(owner, App.Document):
        profile = owner.addObject("Sketcher::SketchObject", name)
    elif owner.TypeId == "App::Part":
        profile = owner.Document.addObject("Sketcher::SketchObject", name)
        owner.addObject(profile)
    else:
        profile = owner.newObject("Sketcher::SketchObject", name)
    profile.Label = label
    if origin is not None:
        profile.Placement = placed(origin)
    return profile


def circle(profile, radius, center=None):
    index = profile.addGeometry(Part.Circle(center or V(), V(0, 0, 1), radius), False)
    if center is not None and center.Length > 0:
        for axis, value in (("X", center.x), ("Y", center.y)):
            if value:
                profile.addConstraint(Sketcher.Constraint("Distance" + axis, index, 3, value))
    else:
        profile.addConstraint(Sketcher.Constraint("Coincident", index, 3, -1, 1))
    return profile.addConstraint(Sketcher.Constraint("Radius", index, radius))


def rectangle(profile, width, depth):
    corners = [V(0, 0, 0), V(width, 0, 0), V(width, depth, 0), V(0, depth, 0)]
    profile.addGeometry([Part.LineSegment(a, b) for a, b in zip(corners, corners[1:] + corners[:1])], False)


def feature(owner, profile, length, name, label, pocket=False):
    doc = profile.Document
    if owner is not None and owner.TypeId == "PartDesign::Body":
        old_tip = owner.Tip
        kind = "PartDesign::Pocket" if pocket else "PartDesign::Pad"
        push = owner.newObject(kind, name)
        push.Profile = profile
        push.Length = length
        owner.Tip = push
        if old_tip is not None and old_tip != profile:
            old_tip.Visibility = False
    else:
        push = doc.addObject("Part::Extrusion", name)
        push.Base = profile
        push.DirMode = "Custom"
        push.Dir = V(0, 0, -1 if pocket else 1)
        push.LengthFwd = length
        push.Solid = True
        if owner is not None:
            owner.addObject(push)
    push.Label = label
    profile.Visibility = False
    return push


def ortho(source, step, count):
    row = Draft.make_ortho_array(source, v_x=step, n_x=count, n_y=1, n_z=1, use_link=True)
    row.Label = "Board 1 row"
    row.AlwaysSyncPlacement = True
    row.ExpandArray = False
    source.Visibility = False
    return row


def convert_to_points(doc, row, index, delta):
    """Use independent station objects, as in H229. Preserve the definition and row placement."""
    # Draft's positions are relative to the row; the source transform is included in an Ortho placement.
    locations = [p.Base for p in row.PlacementList]
    locations[index] = locations[index] + delta
    stations = points(doc, locations)
    doc.recompute()
    result = Draft.make_point_array(row.Base, stations, use_link=True)
    result.Label = row.Label
    result.Placement = row.Placement
    result.AlwaysSyncPlacement = True
    result.ExpandArray = False
    doc.removeObject(row.Name)
    result.Base.Visibility = False
    return result


def build_native(form, spec, count=None, separate=False):
    doc = App.newDocument(f"Structure{form}")
    doc.Label = f"{form} — {'separate piece' if separate else 'journal rebuild'}"
    kind = "App::Part" if form == "A" else "PartDesign::Body"
    # A preserves the historical two pieces in a shared definition. B defaults to A53's joined Pad.
    component = separate or form == "A"
    source = doc.addObject("App::Part", "Component") if component else None
    board = doc.addObject(kind, "Board") if form == "B" or not component else source
    if source is None:
        source = board
    if source != board:
        source.addObject(board)
    source.Label = "Board 1 component" if separate else "Board 1"
    board.Label = "Board 1" if source != board or not component else source.Label
    if form == "B":
        board.AllowCompound = False
    profile = sketch(board, "Circle", "Circle")
    circle(profile, spec.radius)
    base = feature(board, profile, spec.height, "Push", "Push")
    if separate:
        target = doc.addObject(kind, "Piece")
        target.Label = "Separate piece"
        if form == "B":
            target.AllowCompound = False
        source.addObject(target)
    else:
        target = board
    small = sketch(target, "SmallCircle", "Small circle", spec.offset)
    length = "LengthFwd" if form == "A" else "Length"
    small.setExpression("Placement.Base.z", f"{base.Name}.{length}")
    circle(small, spec.piece_radius)
    feature(target, small, spec.piece_height, "SmallPush", "Small push")
    layout = sketch(doc, "Layout", "Drawn lines")
    layout.addGeometry([Part.LineSegment(a, b) for a, b in spec.lines], False)
    row = ortho(source, spec.step, count or spec.count)
    row.Placement = placed(spec.origin)
    doc.recompute(None, True)
    return doc, row


def today_replay(count=None):
    ops = deepcopy(journal()["ops"])
    if count is not None:
        row = ops[8]
        row["count"] = count - 1
        row["new_ids"] = row["new_ids"][:count - 1] + [
            f"benchmark_board_{i}" for i in range(len(row["new_ids"]) + 1, count)
        ]
    session = Session(None)
    session.sync(ops)
    assert len(session.applied) == len(ops)
    assert all(action["status"] == "ok" for action in session.applied), session.applied
    return session.doc, list(session.model.bodies().values())


def open_original(name):
    doc = App.openDocument(str(ORIGINALS[name]))
    return doc, list(Model(doc).bodies().values()) if name == "Today" else [doc.Body]


def save_reopen(doc, label, *objects):
    path = OUT / (label + ".FCStd")
    names = [obj.Name for obj in objects]
    doc.recompute()
    doc.saveAs(str(path))
    App.closeDocument(doc.Name)
    doc = App.openDocument(str(path))
    doc.recompute(None, True)
    return (doc, *(doc.getObject(name) for name in names))


def checked_solids(objects):
    found = solids(objects)
    assert found and all(shape.isValid() and shape.Volume > 0 for shape in found)
    return found


def equivalent(actual, expected):
    """Compare world-space occupancy in both directions, independent of solid partition."""
    actual = Part.makeCompound(actual)
    expected = Part.makeCompound(expected)
    residual = max(actual.cut(expected).Volume, expected.cut(actual).Volume)
    assert residual < 1e-4, residual
    return residual


def cylinder(doc, radius, height, origin, name="Cutter"):
    tool = doc.addObject("Part::Cylinder", name)
    tool.Label = name
    tool.Radius, tool.Height = radius, height
    tool.Placement = placed(origin)
    return tool


def outside_hole(doc, source, point, array_origin=None):
    tool = cylinder(doc, 35, 800, point, "OutsideHole")
    if array_origin is not None:
        for axis in "xyz":
            offset = getattr(point - array_origin, axis)
            tool.setExpression(f"Placement.Base.{axis}", f"{source.Name}.Placement.Base.{axis} + ({offset}) * 1 mm")
    cut = doc.addObject("Part::Cut", "OutsideCut")
    cut.Label = "Row with one outside hole"
    cut.Base, cut.Tool = source, tool
    source.Visibility = tool.Visibility = False
    doc.recompute()
    return cut


def inside_hole(doc, form, x=-220, y=0):
    """Cut through the member definition, then let the row re-evaluate."""
    owner = doc.Board if form == "B" else doc.Component
    profile = sketch(owner, "HoleCircle", "Inside hole circle", V(0, 0, Replay.read().height))
    circle(profile, 35, V(x, y, 0))
    if form == "B":
        pocket = feature(owner, profile, 400, "InsideHole", "Inside hole", pocket=True)
        pocket.Type = 1
        return pocket
    cutter = feature(owner, profile, 400, "InsideTool", "Inside hole tool", pocket=True)
    cut = doc.addObject("Part::Cut", "InsideHole")
    owner.addObject(cut)
    cut.Base, cut.Tool = doc.Push, cutter
    cut.Label = "Inside hole"
    doc.Push.Visibility = cutter.Visibility = False
    return cut

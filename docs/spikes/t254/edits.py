"""Recompute checks for operations a FreeCAD user can make from the tree."""
from math import pi

from features import pocket
from structures import (
    App, Model, Replay, Sketcher, V, checked_solids, circle, convert_to_points,
    equivalent, inside_hole, outside_hole, placed, save_reopen, sketch,
)


def set_radius(profile):
    radius = profile.Geometry[0].Radius
    for i, constraint in enumerate(profile.Constraints):
        if constraint.Type in ("Radius", "Diameter"):
            value = (radius + 5) * (2 if constraint.Type == "Diameter" else 1)
            profile.setDatum(i, App.Units.Quantity(f"{value} mm"))
            return radius
    profile.addConstraint(Sketcher.Constraint("Radius", 0, radius + 5))
    return radius


def volumes(objects):
    return [solid.Volume for solid in checked_solids(objects)]


def parameters(doc, name, objects):
    pattern = doc.LinearPattern if name == "William" else doc.Array
    count_key = {"William": "Occurrences", "Today": "Count"}.get(name, "NumberX")
    profile = doc.Sketch if name == "William" else doc.Circle
    if name == "Today":
        pull = doc.Extrude001
    else:
        pull = doc.Pad001 if name == "William" else doc.SmallPush
    length = "Length" if name in ("William", "B") else "LengthFwd"
    original = volumes(objects)
    radius = set_radius(profile)
    doc.recompute()
    grown = volumes(objects)
    assert len(grown) == len(original) and sum(grown) > sum(original)
    assert abs(profile.Geometry[0].Radius - radius - 5) < 1e-5
    setattr(pull, length, getattr(pull, length).Value + 9)
    doc.recompute()
    longer = volumes(objects)
    assert len(longer) == len(original) and sum(longer) > sum(grown)
    setattr(pattern, count_key, getattr(pattern, count_key) - 1)
    doc.recompute()
    new_count = len(volumes(objects))
    per_station = 2 if name in ("A", "Today") else 1
    assert new_count == len(original) - (0 if name == "Today" else per_station)
    doc, *objects = save_reopen(doc, f"{name}-parameters", *objects)
    assert len(volumes(objects)) == new_count
    App.closeDocument(doc.Name)
    return f"Radius {radius:.2f} → {radius + 5:.2f} mm. Height +9 mm. {len(original)} → {new_count} solids"


def move_member(doc, name, objects, spec):
    before = checked_solids(objects)
    delta = V(60, 20, 9)
    if name == "William":
        assert not any(obj.TypeId == "App::LinkElement" for obj in doc.Objects)
        App.closeDocument(doc.Name)
        return "LinearPattern exposes count and spacing with no per-occurrence Placement"
    if name == "Today":
        model = Model(doc)
        original = next(member for member in model.row_members(doc.Array) if member.SSArrayIndex == 1)
        assembly = model.assembly_of(original)
        assert assembly is not None
        # Today's paired assembly uses a placement holder; this is the same detach used by Move inside.
        model.op_detach({"targets": [original.BodyId]})
        model.op_move({"id": "trialMove", "targets": [assembly.AssemblyId], "vector": list(delta)})
        doc, *objects = save_reopen(doc, f"{name}-moved", *objects)
    else:
        row = convert_to_points(doc, objects[0], 1, delta)
        doc, row = save_reopen(doc, f"{name}-point", row)
        objects = [row]
    expected = []
    second = spec.origin + spec.step
    for shape in before:
        if abs(shape.CenterOfMass.y - second.y) < 100:
            shape = shape.copy()
            shape.translate(delta)
        expected.append(shape)
    equivalent(checked_solids(objects), expected)
    App.closeDocument(doc.Name)
    return "One station moved +60, +20, +9 mm" + (" with the worker's detach" if name == "Today" else " via Point Array")


def shared_cut(doc, name, x, y, z):
    if name in ("A", "B"):
        return inside_hole(doc, name)
    if name == "Today":
        model = Model(doc)
        dfn = doc.Board
        profile = sketch(dfn, "InsideCircle", "Inside hole circle", V(0, 0, Replay.read().height))
        circle(profile, 35, V(-220, 0, 0))
        tool = doc.addObject("Part::Extrusion", "InsideTool")
        tool.Base = profile
        tool.DirMode, tool.Dir, tool.LengthFwd, tool.Solid = "Custom", V(0, 0, -1), 400, True
        model.put_in(dfn, tool)
        cut = model.boolean(dfn, tool, -400, "trialInsideHole")
        doc.recompute()
        return cut
    profile = sketch(doc.Body, "SharedBore", "Shared bore", V(0, 0, z))
    circle(profile, 4, V(x, y, 0))
    cut = pocket(doc.Body, profile, 300)
    cut.Type = 1
    cut.Label = "Pocket on first occurrence"
    doc.recompute()
    pattern = doc.Body.newObject("PartDesign::LinearPattern", "HolePattern")
    pattern.Label = "Repeat the Pocket"
    pattern.Originals = [cut]
    pattern.Direction = doc.LinearPattern.Direction
    pattern.setExpression("Length", "LinearPattern.Length")
    pattern.setExpression("Occurrences", "LinearPattern.Occurrences")
    doc.Body.Tip = pattern
    cut.Visibility = False
    doc.recompute()
    return pattern


def cut_both(doc, name, objects, spec):
    initial = checked_solids(objects)
    radius = 35
    if name == "William":
        source = doc.Body
        count = doc.LinearPattern.Occurrences
        dx = doc.LinearPattern.Length.Value / (count - 1)
        big = doc.Sketch.Geometry[0]
        x, y = big.Center.x, big.Center.y
        z = max(shape.BoundBox.ZMax for shape in initial) + 1
        point = V(x + dx + big.Radius * 0.4, y, -1)
    elif name == "Today":
        source = doc.addObject("Part::Compound", "RowCompound")
        source.Links = objects
        source.Label = "Linked row"
        for obj in objects:
            obj.Visibility = False
        count = spec.count
        point = spec.origin + spec.step + V(10, 150, -1)
    else:
        source = objects[0]
        count = source.NumberX
        point = spec.origin + spec.step + V(10, 150, -1)
    array_origin = source.Placement.Base if name in ("A", "B") else None
    doc.recompute()
    cut = outside_hole(doc, source, point, array_origin)
    outside = checked_solids([cut])
    before_volumes = sorted(s.Volume for s in initial)
    after_volumes = sorted(s.Volume for s in outside)
    assert len(before_volumes) == len(after_volumes)
    assert sum(abs(a - b) > 1e-5 for a, b in zip(before_volumes, after_volumes)) == 1
    removed_outside = sum(before_volumes) - sum(after_volumes)
    shared_cut(doc, name, x + big.Radius * 0.4 if name == "William" else 0,
               y if name == "William" else 0, z if name == "William" else 0)
    doc.recompute()
    inside = checked_solids([source])
    after_both = checked_solids([cut])
    removed_inside = sum(before_volumes) - sum(s.Volume for s in inside)
    assert removed_inside > 0
    if name != "William":
        assert abs(removed_inside - pi * radius**2 * spec.height * count) < 1e-3
        assert abs(sum(s.Volume for s in inside) - sum(s.Volume for s in after_both) - removed_outside) < 1e-3
    else:
        # In William's file the two bores overlap at station 2. Check that
        # all six occurrences were cut before applying the outer cut.
        assert len(inside) == count
        assert all(a.Volume - b.Volume > 1 for a, b in zip(
            sorted(initial, key=lambda s: s.CenterOfMass.x), sorted(inside, key=lambda s: s.CenterOfMass.x)
        ))
    assert len(after_both) == len(initial)
    doc, source, cut = save_reopen(doc, f"{name}-both-cuts", source, cut)
    equivalent(checked_solids([cut]), after_both)
    if array_origin is not None:
        shift = V(30, -70, 40)
        source.Placement = placed(source.Placement.Base + shift)
        doc.recompute()
        assert (cut.Tool.Placement.Base - point - shift).Length < 1e-6
        for shape in after_both:
            shape.translate(shift)
        equivalent(checked_solids([cut]), after_both)
    App.closeDocument(doc.Name)
    return f"One outside cut. Inside cut reached {count} stations. Both survived reopen."

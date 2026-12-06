"""PartDesign capability fixtures on separate, editable FreeCAD documents."""
from math import pi, sqrt

from structures import (
    App, Model, Part, V, bounds, checked_solids, circle, equivalent, feature, placed, rectangle,
    save_reopen, sketch,
)


def near(actual, expected):
    assert abs(actual - expected) < 1e-5, (actual, expected)


def stock(doc, name, size, origin=None, native=True):
    owner = doc.addObject("PartDesign::Body", name) if native else Model(doc).new_board(name)
    owner.Label = name
    if native:
        owner.AllowCompound = False
    if origin is not None:
        owner.Placement = placed(origin)
    width, depth, height = size
    if native:
        profile = sketch(owner, "StockOutline", "Stock outline")
        rectangle(profile, width, depth)
        pad = feature(owner, profile, height, "StockPad", "Stock")
    else:
        model = Model(doc)
        profile = model.plane_feature(V(), V(width, 0, 0), V(0, depth, 0), "Stock outline")
        model.put_in(owner, profile)
        pad = model.extrusion(profile, V(0, 0, 1), height, "Stock")
        model.set_tip(owner, pad)
    doc.recompute()
    return owner, pad


def pocket(owner, profile, length=50):
    old_tip = owner.Tip
    result = owner.newObject("PartDesign::Pocket", "Pocket")
    result.Profile = profile
    result.Length = length
    owner.Tip = result
    profile.Visibility = False
    if old_tip is not None:
        old_tip.Visibility = False
    return result


def cross_cut(mode):
    doc = App.newDocument("CrossCut")
    doc.Label = f"Cross-board hole — {mode}"
    bodies = [stock(doc, f"Board{i + 1}", (80, 60, 12), V(0, 0, z))[0] for i, z in enumerate((0, 25))]
    master = sketch(doc, "Bore", "Shared bore profile", V(0, 0, 40))
    radius = circle(master, 5, V(30, 28, 0))
    master.renameConstraint(radius, "BoreRadius")
    master.Visibility = False
    for body in bodies:
        if mode == "Copy":
            profile = sketch(body, "BoreCopy", "Bore profile copy", V(0, 0, 40 - body.Placement.Base.z))
            i = circle(profile, 5, V(30, 28, 0))
            profile.setExpression(f"Constraints[{i}]", f"{master.Name}.Constraints.BoreRadius")
        else:
            profile = body.newObject("PartDesign::" + mode, "BoreBinder")
            profile.Label = "Shared bore binder"
            profile.Support = [(master, [""])]
            if mode == "ShapeBinder":
                profile.TraceSupport = True
            doc.recompute()
        p = pocket(body, profile)
        p.Type = 1
        doc.recompute()
    doc, master, *bodies = save_reopen(doc, "Cross-" + mode, master, *bodies)
    before = tuple(round(body.Shape.Volume, 2) for body in bodies)
    for radius in (5, 7):
        master.setDatum("BoreRadius", App.Units.Quantity(f"{radius} mm"))
        doc.recompute()
        for body in bodies:
            if body.Tip.Shape.isNull() or "Invalid" in body.Tip.State:
                App.closeDocument(doc.Name)
                return "Pocket failed. Profile remains editable."
            near(body.Shape.Volume, 80 * 60 * 12 - pi * radius**2 * 12)
    after = tuple(round(body.Shape.Volume, 2) for body in bodies)
    App.closeDocument(doc.Name)
    return f"{before[0]:,.2f} → {after[0]:,.2f} mm³ on both boards"


def mirror_body():
    doc = App.newDocument("MirrorBoard")
    body, pad = stock(doc, "Board", (80, 60, 12), V(110, 3, 5))
    mirror = doc.addObject("Part::Mirroring", "MirroredBoard")
    mirror.Source = body
    mirror.Normal = V(1, 0, 0)
    mirror.Base = V(20, 0, 0)
    doc, body, pad, mirror = save_reopen(doc, "BodyMirror", body, pad, mirror)
    assert bounds(Part.getShape(mirror)) == (-150, 3, 5, -70, 63, 17)
    pad.Length = 15
    doc.recompute()
    assert bounds(Part.getShape(mirror)) == (-150, 3, 5, -70, 63, 20)
    near(checked_solids([mirror])[0].Volume, 80 * 60 * 15)
    App.closeDocument(doc.Name)
    return "Whole Body mirrored about X=20. Source Pad edit followed."


def fit_and_stop(angled=False):
    doc = App.newDocument("AngledFit" if angled else "FitAndStop")
    target, top = stock(doc, "StopBoard", (80, 60, 12), V(0, 0, 18))
    bound = f"{target.Name}.Placement.Base.z + {top.Name}.Length"
    if angled:
        fit = doc.addObject("PartDesign::Body", "Follower")
        fit.AllowCompound = False
        plane = fit.newObject("PartDesign::Plane", "FitPlane")
        plane.Label = "Sloped stop plane"
        plane.Placement = App.Placement(V(), App.Rotation(V(1, 0, 0), 45))
        plane.setExpression("Placement.Base.z", bound)
        profile = sketch(fit, "EndProfile", "Follower profile")
        rectangle(profile, 40, 30)
        # A Pad grows to an independent datum instead of a generated face.
        length = feature(fit, profile, 40, "FittedPad", "Fit to plane")
        length.Type = 3
        length.UpToFace = (plane, [""])
        fit.Tip = length
        doc, target, top, length = save_reopen(doc, "AngledFit", target, top, length)
        for offset in (18, 24):
            target.Placement = placed(V(0, 0, offset))
            doc.recompute()
            candidate = checked_solids([length])[0]
            near(candidate.Volume, 40 * 30 * (offset + 12 + 15))
        App.closeDocument(doc.Name)
        return "45° placed datum. Average fitted thickness followed 45 → 51 mm."

    fit, length = stock(doc, "Follower", (40, 30, 40))
    length.setExpression("Length", bound)
    source, _ = stock(doc, "Source", (80, 60, 60))
    profile = sketch(source, "BlindBore", "Blind bore", V(0, 0, 60))
    circle(profile, 5, V(30, 28, 0))
    end = pocket(source, profile)
    end.setExpression("Length", f"60 mm - ({bound})")
    doc, target, top, length, end = save_reopen(doc, "FitAndStop", target, top, length, end)
    for offset, thickness in ((18, 12), (24, 15)):
        target.Placement = placed(V(0, 0, offset))
        top.Length = thickness
        doc.recompute()
        stop = offset + thickness
        near(length.Length.Value, stop)
        near(end.Length.Value, 60 - stop)
        near(end.Shape.Volume, 80 * 60 * 60 - pi * 5**2 * (60 - stop))
    App.closeDocument(doc.Name)
    return "After target move and resize, Pad 30 → 39 mm and Pocket 30 → 21 mm"


def booleans(form, op, overlap=True):
    doc = App.newDocument("BooleanTrial")
    left, _ = stock(doc, "Target", (80, 60, 12))
    tool, tp = stock(doc, "Tool", (50, 60, 12), V(40 if overlap else 90, 0, 0))
    if form == "B":
        result = left.newObject("PartDesign::Boolean", "Result")
        result.setObjects([tool])
        result.Type = {"Union": 0, "Subtract": 1, "Intersect": 2}[op]
        left.Tip = result
    else:
        kind = {"Union": "Fuse", "Subtract": "Cut", "Intersect": "Common"}[op]
        result = doc.addObject("Part::" + kind, "Result")
        result.Base, result.Tool = left, tool
    doc, tp, result = save_reopen(doc, f"Boolean-{form}-{op}-{overlap}", tp, result)
    for height in (12, 8):
        tp.Length = height
        doc.recompute()
        if not overlap and form == "B":
            failed = "Invalid" in result.State or result.Shape.isNull()
            App.closeDocument(doc.Name)
            return "Invalid with single-solid policy" if failed else "Produced multiple solids"
        base_volume, tool_volume = 80 * 60 * 12, 50 * 60 * height
        common = 40 * 60 * height if overlap else 0
        volume = {"Union": base_volume + tool_volume - common, "Subtract": base_volume - common,
                  "Intersect": common}[op]
        near(result.Shape.Volume, volume)
        assert len(checked_solids([result])) == (1 if overlap else 2)
    App.closeDocument(doc.Name)
    return "Editable source Pads and recomputed shape"


def benchmark_build(native, long_chain):
    doc = App.newDocument("Performance")
    model = Model(doc)
    board, _ = stock(doc, "Panel", (1200, 600, 18), native=native)
    coords = [(70 + 140 * i, 65 + 92 * j) for j in range(6) for i in range(8)]
    if long_chain:
        coords = coords[:20]
        for i, (x, y) in enumerate(coords):
            cutting = i % 2 == 0
            profile = sketch(board, "EditCircle", f"Profile {i + 1}", V(0, 0, 18))
            circle(profile, 12, V(x, y, 0))
            edit = feature(board, profile, 24 if cutting else 7, "Edit", f"Edit {i + 1}", pocket=cutting)
            if not native:
                model.boolean(board, edit, -24 if cutting else 7, str(i))
                edit.Visibility = False
            doc.recompute()
    elif native:
        profile = sketch(board, "Bores", "48 hole circles", V(0, 0, 18))
        for x, y in coords:
            circle(profile, 12, V(x, y, 0))
        finish = pocket(board, profile)
        finish.Type = 1
    else:
        for i, (x, y) in enumerate(coords):
            profile = sketch(board, "Bore", f"Hole {i + 1}", V(0, 0, 18))
            circle(profile, 12, V(x, y, 0))
            edit = feature(board, profile, 24, "Cutter", f"Cutter {i + 1}", pocket=True)
            model.boolean(board, edit, -24, str(i))
            edit.Visibility = False
    doc.recompute(None, True)
    found = checked_solids([board])
    change = (10 * (18 - 7)) if long_chain else 48 * 18
    near(found[0].Volume, 1200 * 600 * 18 - pi * 12**2 * change)
    return doc, board

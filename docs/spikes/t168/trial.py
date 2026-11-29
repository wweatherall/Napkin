"""Run all checks with run.sh. Each case uses a fresh document and a forced recompute after reopening."""
import json
import os
import shutil
from pathlib import Path
import struct
import sys
import traceback
from zipfile import ZipFile
from xml.etree import ElementTree as ET

sys.path.insert(0, os.environ["NAPKIN_ARRAY_TRIAL_SOURCE"])
from rows import App, COUNT, Draft, FORMS, MEMBER, Model, Part, STEP, V, VOLUME
from rows import bounds, build, member, origins, placed, points, read_solids, row_object, solids
from export import add_drawing_page, material_of, write_glb

OUT = Path(os.environ["NAPKIN_ARRAY_TRIAL"])
BASELINE = [(i * STEP, 0, 0) for i in range(COUNT)]
App.ParamGet("User parameter:BaseApp/Preferences/Document").SetUnsigned("CountBackupFiles", 0)


def reopen(doc, filename):
    path = OUT / (filename + ".FCStd")
    doc.recompute()
    doc.saveAs(str(path))
    App.closeDocument(doc.Name)
    doc = App.openDocument(str(path))
    doc.recompute(None, True)
    return doc


def visible_objects(doc, form):
    if form == "Today":
        return list(Model(doc).bodies().values())
    replacement = doc.getObject("Replacement")
    return [row_object(doc, form)] + ([replacement] if replacement is not None else [])


def check_row(doc, form, expected, volume=VOLUME):
    shapes = solids(visible_objects(doc, form))
    actual = origins(shapes)
    assert actual == sorted(expected), (form, actual, expected)
    assert all(shape.isValid() and abs(shape.Volume - volume) < 1e-5 for shape in shapes), form


def link_at(doc, source, position, name="Replacement"):
    link = doc.addObject("App::Link", name)
    link.LinkedObject = source
    link.Placement = placed(position)
    link.Visibility = True
    return link


def mask(row, index):
    # Visibility on the row affects its compound. Visibility on the child does not.
    row.setElementVisible(str(index), False)


def inventory(form, doc):
    check_row(doc, form, BASELINE)
    path = OUT / (form + "-inventory.FCStd")
    with ZipFile(path) as file:
        xml = ET.fromstring(file.read("Document.xml"))
    types = {o.get("name"): o.get("type") for o in xml.findall("./Objects/Object")}
    with (OUT / (form + "-properties.txt")).open("w") as log:
        for obj in xml.findall("./ObjectData/Object"):
            name = obj.get("name")
            props = ", ".join(p.get("name") for p in obj.findall("./Properties/Property"))
            print(name, types[name], props, file=log)
    return doc


def picking(form, doc):
    obj = member(doc, form)
    if form == "Today":
        assert bounds(Part.getShape(obj))[:3] == BASELINE[MEMBER]
        return doc
    row = row_object(doc, form)
    assert obj.TypeId == "App::LinkElement" and obj.LinkedObject == doc.Board
    assert row.getSubObject(f"{MEMBER}.", 1) == obj
    expected = BASELINE[MEMBER] if form == "Ortho" else (MEMBER, 0, 0)
    assert bounds(Part.getShape(obj))[:3] == expected
    row.AlwaysSyncPlacement = True
    doc = reopen(doc, form + "-pick-synced")
    assert bounds(Part.getShape(member(doc, form)))[:3] == BASELINE[MEMBER]
    check_row(doc, form, BASELINE)
    return doc


def direct_edit(form, doc):
    obj = member(doc, form)
    obj.Placement = placed(V(160, 28, 9))
    try:
        obj.LinkedObject = doc.Stock
    except AttributeError as error:
        assert "read-only" in str(error)
    else:
        raise AssertionError("Expanded member accepted a different definition")
    doc = reopen(doc, form + "-direct-edit")
    assert bounds(Part.getShape(member(doc, form)))[:3] == (160, 28, 9)
    assert origins(row_object(doc, form).Shape.Solids) == BASELINE
    check_row(doc, form, BASELINE)
    member(doc, form).Visibility = False
    doc = reopen(doc, form + "-child-hidden")
    check_row(doc, form, BASELINE)
    row_object(doc, form).AlwaysSyncPlacement = True
    doc = reopen(doc, form + "-direct-edit-reset")
    assert bounds(Part.getShape(member(doc, form)))[:3] == BASELINE[MEMBER]
    return doc


def move(form, doc, axis):
    offset = {"X": V(8, 0, 0), "Y": V(0, -31, 0), "Z": V(0, 0, 9)}[axis]
    end = V(*BASELINE[MEMBER]) + offset
    if form == "Today":
        Model(doc).op_move({"targets": [f"B{MEMBER}"], "vector": list(offset), "detach": True})
    elif form == "Point":
        doc.Station003.X, doc.Station003.Y, doc.Station003.Z = end.x, end.y, end.z
        doc.PointArray.AlwaysSyncPlacement = True
    elif form == "Path" and axis == "X":
        # A single station can slide along a path by adjusting its two adjacent gaps.
        row = doc.PathArray
        row.UseSpacingPattern = True
        row.SpacingPattern = [1, 1, 1 + offset.x / STEP, 1 - offset.x / STEP, 1, 1, 1]
        row.AlwaysSyncPlacement = True
    else:
        row = row_object(doc, form)
        row.AlwaysSyncPlacement = True
        mask(row, MEMBER)
        link_at(doc, doc.Board, end)
    for name in ("Front", "Top", "Right", "Iso"):
        view = doc.getObject(name)
        if view is not None:
            view.Source = visible_objects(doc, form)
    doc = reopen(doc, form + "-moved-" + axis)
    expected = BASELINE.copy()
    expected[MEMBER] = tuple(end)
    check_row(doc, form, expected)
    if form == "Point" or (form == "Path" and axis == "X"):
        assert bounds(Part.getShape(member(doc, form)))[:3] == tuple(end)
    return doc, expected


def parameters(form, doc):
    row = row_object(doc, form)
    if form != "Today":
        row.AlwaysSyncPlacement = True
    if form == "Today":
        row.Count = 4
        doc = reopen(doc, form + "-count")
        check_row(doc, form, BASELINE)
        doc.Array.Step = V(60, 0, 0)
        doc = reopen(doc, form + "-fixed")
        check_row(doc, form, [(i * 60, 0, 0) for i in range(8)])
        row = doc.Array
        row.Distributed = True
        row.Count = 7
        row.Span = V(420, 0, 0)
        row.setExpression("Step.x", "Span.x / Count")  # same expression as new_array(divide=True)
    elif form == "Ortho":
        row.NumberX = 6
        doc = reopen(doc, form + "-count")
        check_row(doc, form, BASELINE[:6])
        row = doc.Array
        row.IntervalX = V(60, 0, 0)
        doc = reopen(doc, form + "-fixed")
        check_row(doc, form, [(i * 60, 0, 0) for i in range(6)])
        row = doc.Array
        row.NumberX = 8
        row.addProperty("App::PropertyLength", "Span", "Spacing")
        row.Span = 420
        row.setExpression("IntervalX.x", "Span / (NumberX - 1)")
    elif form == "Point":
        assert row.getEditorMode("Count") == ["ReadOnly"]
        earlier = doc.Stations.Links
        doc.Stations.Links = earlier[:6]
        for station in earlier[6:]:
            doc.removeObject(station.Name)
        doc = reopen(doc, form + "-count")
        check_row(doc, form, BASELINE[:6])
        for i, station in enumerate(doc.Stations.Links):
            station.X = 60 * i
        doc = reopen(doc, form + "-fixed")
        check_row(doc, form, [(i * 60, 0, 0) for i in range(6)])
        # A shared parameter lives upstream of the points to avoid a cycle.
        driver = doc.addObject("App::Placement", "Spacing")
        driver.addProperty("App::PropertyLength", "Span")
        driver.addProperty("App::PropertyInteger", "Stations")
        driver.Span, driver.Stations = 420, 8
        extra = points(doc, [V(360, 0, 0), V(420, 0, 0)])
        doc.Stations.Links = doc.Stations.Links + extra.Links
        doc.removeObject(extra.Name)
        for i, station in enumerate(doc.Stations.Links):
            station.setExpression("X", f"Spacing.Span * {i} / (Spacing.Stations - 1)")
    else:
        row.Count = 6
        doc = reopen(doc, form + "-count")
        check_row(doc, form, [(i * 70, 0, 0) for i in range(6)])
        row = doc.PathArray
        row.SpacingMode = "Fixed count and spacing"
        row.SpacingUnit = 60
        doc = reopen(doc, form + "-fixed")
        check_row(doc, form, [(i * 60, 0, 0) for i in range(6)])
        row = doc.PathArray
        row.SpacingMode = "Fixed count"
        row.Count = 8
        doc.Rail.X2 = 420
    doc = reopen(doc, form + "-distributed")
    check_row(doc, form, [(i * 60, 0, 0) for i in range(8)])
    if form == "Today":
        doc.Array.Count = 5
        expected = [(84 * i, 0, 0) for i in range(8)]  # existing links run on past the span
    elif form == "Ortho":
        doc.Array.NumberX = 6
        expected = [(84 * i, 0, 0) for i in range(6)]
    elif form == "Point":
        for station in doc.Stations.Links[6:]:
            doc.removeObject(station.Name)
        doc.Spacing.Stations = 6
        expected = [(84 * i, 0, 0) for i in range(6)]
    else:
        doc.PathArray.Count = 6
        expected = [(84 * i, 0, 0) for i in range(6)]
    doc = reopen(doc, form + "-distributed-count")
    check_row(doc, form, expected)
    if form == "Path":
        doc.PathArray.SpacingMode = "Fixed count and spacing"
        doc.PathArray.SpacingUnit = 90
        doc = reopen(doc, form + "-fixed-path-limit")
        # PathArray writes its realized count back through the link extension.
        check_row(doc, form, [(90 * i, 0, 0) for i in range(5)])
        assert doc.PathArray.Count == 5
    return doc


def unique(form, doc):
    model = Model(doc)
    if form == "Today":
        model.op_make_unique({"targets": [f"B{MEMBER}"]})
    else:
        row = row_object(doc, form)
        row.AlwaysSyncPlacement = True
        if form == "Point":
            doc.Stations.Links = [point for point in doc.Stations.Links if point != doc.Station003]
        else:
            mask(row, MEMBER)
        copy = doc.copyObject(doc.Board, True)
        copy.Label = "Unique board definition"
        copy.Visibility = False
        link = link_at(doc, copy, V(*BASELINE[MEMBER]))
        if form == "Point":
            # Keep the point as the independent board's driver after taking it out of the array.
            for axis in "xyz":
                link.setExpression(f".Placement.Base.{axis}", f"Station003.{axis.upper()}")
    doc = reopen(doc, form + "-unique")
    obj = Model(doc).definition(member(doc, form)) if form == "Today" else doc.Replacement.LinkedObject
    original = Model(doc).definition(member(doc, form, 0)) if form == "Today" else doc.Board
    assert obj != original
    obj.Tip.Height = 17
    original.Tip.Width = 24
    doc = reopen(doc, form + "-unique-edited")
    shapes = solids(visible_objects(doc, form))
    assert origins(shapes) == BASELINE
    assert sorted(round(s.Volume) for s in shapes) == sorted([40 * 24 * 12] * 7 + [40 * 20 * 17])
    if form == "Point":
        doc.Station003.Y = -31
        doc = reopen(doc, "Point-unique-station-edited")
        assert bounds(Part.getShape(doc.Replacement))[:3] == (150, -31, 0)
        assert len(read_solids(doc, form)) == 7
        exported = origins(read_step(doc, form, "unique"))
        expected = origins(solids(visible_objects(doc, form)))
        assert exported == expected, (exported, expected)
    return doc


def paint(form, doc):
    from common import material_card

    first, second = "white-oak", "black-walnut"
    oak, walnut = material_card(first), material_card(second)
    assert oak is not None and walnut is not None
    model = Model(doc)
    if form == "Today":
        model.op_set_material({"targets": ["B0"], "material": first})
        doc = reopen(doc, "Today-painted")
        model = Model(doc)
        assert {material_of(model, obj) for obj in model.bodies().values()} == {first}
        assert model.definition(model.body("B0")).Tip.ShapeMaterial.Name == oak.Name
        model.op_make_unique({"targets": [f"B{MEMBER}"]})
        model.op_set_material({"targets": [f"B{MEMBER}"], "material": second})
    else:
        # Trial of the existing Napkin material key on a shared definition.
        doc.Board.SSMaterial = first
        doc.Board.Tip.ShapeMaterial = oak
        doc = reopen(doc, form + "-painted")
        assert row_object(doc, form).Base.SSMaterial == first
        assert {o.LinkedObject.SSMaterial for o in row_object(doc, form).ElementList} == {first}
        assert {o.LinkedObject.Tip.ShapeMaterial.Name for o in row_object(doc, form).ElementList} == {oak.Name}
        mask(row_object(doc, form), MEMBER)
        copy = doc.copyObject(doc.Board, True)
        copy.Visibility = False
        copy.SSMaterial = second
        copy.Tip.ShapeMaterial = walnut
        link_at(doc, copy, V(*BASELINE[MEMBER]))
    doc = reopen(doc, form + "-painted-one")
    if form == "Today":
        model = Model(doc)
        materials = [material_of(model, obj) for obj in model.bodies().values()]
        assert model.definition(model.body(f"B{MEMBER}")).Tip.ShapeMaterial.Name == walnut.Name
    else:
        assert doc.Replacement.LinkedObject.Tip.ShapeMaterial.Name == walnut.Name
        materials = [row_object(doc, form).Base.SSMaterial] * 7 + [doc.Replacement.LinkedObject.SSMaterial]
    assert materials.count(first) == 7 and materials.count(second) == 1
    check_row(doc, form, BASELINE)
    return doc


def delete(form, doc, index):
    if form == "Today":
        Model(doc).op_delete({"targets": [f"B{index}"]})
    elif form == "Point":
        point = doc.Stations.Links[index]
        doc.Stations.Links = [obj for obj in doc.Stations.Links if obj != point]
        doc.removeObject(point.Name)
    else:
        mask(row_object(doc, form), index)
    doc = reopen(doc, f"{form}-deleted-{index}")
    check_row(doc, form, [p for i, p in enumerate(BASELINE) if i != index])
    if index == 0:
        if form == "Today":
            assert doc.Array.SSSource == "B1"
            source = Model(doc).definition(Model(doc).body("B1"))
        else:
            source = row_object(doc, form).Base
            assert source == doc.Board
        source.Tip.Height = 15
        doc = reopen(doc, f"{form}-deleted-source-edited")
        check_row(doc, form, BASELINE[1:], volume=40 * 20 * 15)
    return doc


def assembly(form, doc):
    model = Model(doc)
    if form == "Today":
        ids = list(model.bodies())
        model.op_make_assembly({"targets": ids, "new_id": "OriginalAssembly"})
        model.op_move({"id": "CopyRow", "targets": ids, "copy": True, "vector": [0, 60, 0],
                       "new_ids": [f"C{i}" for i in range(8)], "groups": {"OriginalAssembly": ["CopyAssembly"]}})
        doc = reopen(doc, form + "-assembly")
        copied = Model(doc).assemblies()["CopyAssembly"].Group
    else:
        group = doc.addObject("App::DocumentObjectGroup", "Assembly")
        row = row_object(doc, form)
        group.addObject(row)
        group.addObject(link_at(doc, row, V(0, 60, 0), "RowCopy"))
        doc = reopen(doc, form + "-assembly")
        copied = [doc.RowCopy]
        assert row_object(doc, form) in doc.Assembly.Group and doc.RowCopy in doc.Assembly.Group
    assert origins(solids(copied)) == [(x, 60, 0) for x, _, _ in BASELINE]
    source = Model(doc).definition(member(doc, form, 0)) if form == "Today" else doc.Board
    source.Tip.Height = 16
    if form != "Today":
        row = row_object(doc, form)
        row.AlwaysSyncPlacement = True
        if form == "Point":
            doc.Station003.X = 158
        elif form == "Ortho":
            row.IntervalX = V(55, 0, 0)
        else:
            doc.Rail.X2 = 385
    doc = reopen(doc, form + "-assembly-edited")
    copied = Model(doc).assemblies()["CopyAssembly"].Group if form == "Today" else [doc.RowCopy]
    copied_solids = solids(copied)
    assert len(copied_solids) == COUNT
    assert all(abs(s.Volume - 40 * 20 * 16) < 1e-5 for s in copied_solids)
    if form == "Point":
        assert (158, 60, 0) in origins(copied_solids)
    elif form in ("Ortho", "Path"):
        assert origins(copied_solids) == [(i * 55, 60, 0) for i in range(COUNT)]
    return doc


def mirror(form, doc):
    plane = {"point": [0, 0, 0], "normal": [0, 1, 0]}
    if form == "Today":
        model = Model(doc)
        model.op_mirror({"targets": [f"B{MEMBER}"], "plane": plane, "new_ids": ["Mirror"]})
        doc = reopen(doc, form + "-mirror")
        model = Model(doc)
        mirrored = model.body("Mirror")
        assert bounds(Part.getShape(mirrored)) == (150, -20, 0, 190, 0, 12)
        model.definition(mirrored).Tip.Height = 16
        model.op_move({"targets": [f"B{MEMBER}"], "vector": [12, 0, 0], "detach": True})
    else:
        # A sub-link may keep a mirror live without materializing a replacement board.
        row = row_object(doc, form)
        row.AlwaysSyncPlacement = True
        doc.recompute()
        src = doc.addObject("App::Link", "MirrorStation")
        src.setLink(row, f"{MEMBER}.")
        src.Visibility = False
        wrapper = doc.addObject("Part::Compound", "MirrorInput")
        wrapper.Links = [src]
        wrapper.Visibility = False
        mirrored = doc.addObject("Part::Mirroring", "Mirror")
        mirrored.Source, mirrored.Base, mirrored.Normal = wrapper, V(), V(0, 1, 0)
        doc = reopen(doc, form + "-mirror")
        assert bounds(Part.getShape(doc.Mirror)) == (150, -20, 0, 190, 0, 12)
        doc.Board.Tip.Height = 16
        if form == "Ortho":
            doc.Array.IntervalX = V(54, 0, 0)
        elif form == "Point":
            doc.Station003.X = 162
        else:
            doc.Rail.X2 = 378
    doc = reopen(doc, form + "-mirror-edited")
    assert bounds(Part.getShape(doc.Mirror)) == (162, -20, 0, 202, 0, 16)
    assert len(read_solids(doc, form)) == (9 if form == "Today" else 8)
    return doc


def cut(form, doc):
    x, _, _ = BASELINE[MEMBER]
    if form == "Today":
        model = Model(doc)
        face = {"body": f"B{MEMBER}", "point": [x + 8, 8, 12], "normal": [0, 0, 1]}
        model.op_rect({"id": "Profile", "plane": {"on": face}, "size": [4, 4], "x": [1, 0, 0]})
        doc.recompute()
        model.op_push_pull({"id": "Hole", "target": {"rect": "Profile"}, "distance": -12})
    else:
        # Napkin would map the world point back through the selected member to the shared tip.
        row = row_object(doc, form)
        row.AlwaysSyncPlacement = True
        doc.recompute()
        place = member(doc, form).Placement
        local = place.inverse().multVec(V(x + 8, 8, 0))
        assert (local - V(8, 8, 0)).Length < 1e-5
        source = row.Base
        cutter = doc.addObject("Part::Box", "HoleTool")
        cutter.Length, cutter.Width, cutter.Height = 4, 4, 14
        cutter.Placement = placed(local + V(0, 0, -1))
        hole = doc.addObject("Part::Cut", "Hole")
        hole.Base, hole.Tool = source.Tip, cutter
        model = Model(doc)
        model.put_in(source, cutter)
        model.set_tip(source, hole)
    doc = reopen(doc, form + "-cut")
    check_row(doc, form, BASELINE, VOLUME - 4 * 4 * 12)
    return doc


def projection(doc, form):
    return add_drawing_page(doc, visible_objects(doc, form))[1]


def projected_points(view):
    return {(round(v.Point.x, 5), round(v.Point.y, 5))
            for edge in view.getVisibleEdges() for v in edge.Vertexes}


def normalized(points, y_sign=1):
    left = min(x for x, _ in points)
    bottom = min(y_sign * y for _, y in points)
    return {(round(x - left, 4), round(y_sign * y - bottom, 4)) for x, y in points}


def export_and_drawing(form, doc, axis):
    projection(doc, form)
    doc = reopen(doc, form + "-drawing-before-" + axis)
    view = "Front" if axis == "Z" else "Top"
    baseline = projected_points(doc.getObject(view))
    assert len(baseline) == COUNT * 4
    doc, expected = move(form, doc, axis)
    changed = projected_points(doc.getObject(view))
    extent = 12 if axis == "Z" else 20
    expected_projection = {(x + dx, (z if axis == "Z" else y) + dy)
                           for x, y, z in expected for dx in (0, 40) for dy in (0, extent)}
    assert changed != baseline
    assert normalized(expected_projection) in (normalized(changed), normalized(changed, -1)), (
        form, axis, changed, expected_projection
    )
    # STEP is re-read as geometry, independent of the FreeCAD object graph.
    exported = origins(read_step(doc, form, "moved-" + axis))
    mask_case = form == "Ortho" or (form == "Path" and axis != "X")
    if mask_case:
        assert len(exported) == COUNT + 1, (form, axis, exported)
        print(f"\nSTEP object export {form} {axis} produced {exported}", flush=True)
        step = str(OUT / (form + "-evaluated-" + axis + ".step"))
        Part.makeCompound(solids(visible_objects(doc, form))).exportStep(step)
        exported = origins(Part.read(step).Solids)
    assert exported == sorted(expected), (form, axis, "STEP", exported, expected)
    path = str(OUT / (form + "-moved-" + axis + ".glb"))
    write_glb(Model(doc), path)
    with open(path, "rb") as file:
        file.seek(12)
        size, _ = struct.unpack("<I4s", file.read(8))
        glb = json.loads(file.read(size))
    if form == "Today":
        assert len(glb["nodes"]) == 8
        node = next(n for n in glb["nodes"] if n["name"] == f"B{MEMBER}")
        mesh = glb["meshes"][node["mesh"]]
        xyz = glb["accessors"][mesh["primitives"][0]["attributes"]["POSITION"]]["min"]
        x, y, z = expected[MEMBER]
        expected_min = (x, z, -y - 20)
        assert all(abs(1000 * actual - target) < 1e-4 for actual, target in zip(xyz, expected_min)), xyz
    else:
        assert glb["scenes"][0]["nodes"] == []     # unchanged worker does not enumerate Draft members
    return doc


def read_step(doc, form, name):
    import Import

    path = str(OUT / f"{form}-{name}.step")
    Import.export(visible_objects(doc, form), path)
    return Part.read(path).Solids


def history(form, doc):
    other = doc.addObject("Part::Box", "OtherBoard")
    other.Height = 12
    row = row_object(doc, form)
    if form != "Today":
        row.AlwaysSyncPlacement = True
    # One native, hidden spreadsheet with human-readable values; no tree snapshot per edit.
    sheet = doc.addObject("Spreadsheet::Sheet", "RowHistory")
    sheet.Label = "Row history"
    for cell, value in {
        "A1": "Revision", "B1": "Mode", "C1": "Boards", "D1": "Spacing", "E1": "Span",
        "A2": "1", "B2": {"Path": "Fixed count", "Point": "Explicit stations"}.get(form, "Fixed spacing"),
        "C2": "8", "D2": "50 mm", "E2": "350 mm",
    }.items():
        sheet.set(cell, value)
    if form == "Today":
        row.Count, row.Step = 5, V(60, 0, 0)
    elif form == "Ortho":
        row.NumberX, row.IntervalX = 6, V(60, 0, 0)
    elif form == "Point":
        for station in doc.Stations.Links[6:]:
            doc.removeObject(station.Name)
        for i, station in enumerate(doc.Stations.Links):
            station.X = i * 60
    else:
        doc.Rail.X2, row.Count = 300, 6
    other.Height = 21
    doc = reopen(doc, form + "-history")
    sheet = doc.RowHistory
    count, step, span = sheet.get("C2"), sheet.get("D2").Value, sheet.get("E2").Value
    assert (count, step, span) == (8, 50, 350)
    row = row_object(doc, form)
    if form == "Today":
        row.Count, row.Step, row.Span = count - 1, V(step, 0, 0), V(span, 0, 0)
    elif form == "Ortho":
        row.NumberX, row.IntervalX = count, V(step, 0, 0)
    elif form == "Point":
        for i, station in enumerate(doc.Stations.Links):
            station.X = i * step
        extra = points(doc, [V(i * step, 0, 0) for i in range(6, count)])
        doc.Stations.Links = doc.Stations.Links + extra.Links
        doc.removeObject(extra.Name)
    else:
        doc.Rail.X2, row.Count = span, count
    sheet.set("A3", "2")
    sheet.set("B3", "Restore revision 1")
    doc = reopen(doc, form + "-history-restored")
    check_row(doc, form, BASELINE)
    assert doc.OtherBoard.Height.Value == 21 and doc.RowHistory.get("B3") == "Restore revision 1"
    return doc


def convert_ortho(form, doc):
    old = row_object(doc, form)
    stations = points(doc, [V(*xyz) for xyz in origins(read_solids(doc, form))])
    doc.recompute()
    row = Draft.make_point_array(old.Base, stations, use_link=True)
    row.ExpandArray = True
    row.AlwaysSyncPlacement = True
    doc.removeObject(old.Name)
    doc = reopen(doc, "Ortho-to-Point")
    check_row(doc, "Point", BASELINE)
    doc, _ = move("Point", doc, "Z")
    assert doc.PointArray.Base == doc.Board
    assert not doc.Board.Visibility
    return doc


def masked_identity(form, doc):
    row = row_object(doc, form)
    # A mask is indexed by array slot. Removing a point ahead of it shifts the physical boards.
    mask(row, MEMBER)
    if form == "Point":
        old = doc.Stations.Links
        doc.Stations.Links = old[1:]
        doc.removeObject(old[0].Name)
        doc = reopen(doc, "Point-mask-index")
        assert not row_object(doc, form).VisibilityList[MEMBER]
        assert (150, 0, 0) in origins(read_solids(doc, form))
        assert (200, 0, 0) not in origins(read_solids(doc, form))
        doc.Stations.Links[-1].X = 300
        doc = reopen(doc, "Point-duplicate-station")
        assert row_object(doc, form).Count == 6   # coincident coordinates become one point
    return doc


def run_case(form, name, check, *args):
    doc = reopen(build(form), f"{form}-{name}")
    try:
        doc = check(form, doc, *args)
    except Exception:
        print(f"FAILED {form} {name}\n{traceback.format_exc()}", flush=True)
        raise
    App.closeDocument(doc.Name)
    print(f"\nCHECK {form} {name}", flush=True)


for form in FORMS:
    run_case(form, "inventory", inventory)
    run_case(form, "picking", picking)
    if form != "Today":
        run_case(form, "direct-edit-probe", direct_edit)
    run_case(form, "parameters", parameters)
    run_case(form, "whole-and-single-paint", paint)
    run_case(form, "unique", unique)
    run_case(form, "delete-member", delete, MEMBER)
    run_case(form, "delete-original", delete, 0)
    run_case(form, "assembly", assembly)
    run_case(form, "mirror", mirror)
    run_case(form, "shared-hole", cut)
    for axis in "XYZ":
        run_case(form, f"move-{axis}-export-drawing", export_and_drawing, axis)
    run_case(form, "history-probe", history)
    if form == "Ortho":
        run_case(form, "convert-to-points", convert_ortho)
    if form == "Point":
        run_case(form, "mask-and-coincident-stations", masked_identity)
        for source, copy in (("Point-inventory", "headless-GUI-probe"), ("Point-pick-synced", "headless-GUI-synced")):
            shutil.copyfile(OUT / (source + ".FCStd"), OUT / (copy + ".FCStd"))
print("\nARRAY TRIAL PASSED", flush=True)

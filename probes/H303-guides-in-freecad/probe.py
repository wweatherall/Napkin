"""Run inside freecadcmd 1.1.4. See README.md for the isolated runner."""
import json
import os
from pathlib import Path
import platform
import re
from statistics import median
import struct
import subprocess
import sys
from time import perf_counter_ns
import traceback
from xml.etree import ElementTree
from zipfile import ZipFile

import FreeCAD as App
import Part
import Sketcher

REPO = Path(os.environ["GUIDE_PROBE_REPO"])
OUT = Path(os.environ["GUIDE_PROBE_OUT"])
sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO / "worker"))
from session import Session
from test_link import board_ops

V = App.Vector
Constraint = Sketcher.Constraint
PLANES = (
    (V(0, 0, 0), V(0, 0, 1)),
    (V(0, 0, 18), V(0, 0, 1)),
    (V(0, 0, 110), V(0, 0, 1)),
    (V(0, 0, 0), V(0, 1, 0)),
    (V(0, 100, 0), V(0, 1, 0)),
    (V(0, 0, 0), V(1, 0, 0)),
)


def line(y):
    return Part.LineSegment(V(-2000, y, 0), V(2000, y, 0))


def guide_sketch(doc, group, plane):
    sketch = doc.addObject("Sketcher::SketchObject", "GuidePlane")
    origin, normal = plane
    sketch.Placement = App.Placement(origin, App.Rotation(V(0, 0, 1), normal))
    group.addObject(sketch)
    return sketch


def add_guides(sketch, start, count):
    indices = sketch.addGeometry([line(10 + 13 * i) for i in range(start, start + count)], True)
    sketch.addConstraint([Constraint("Block", i) for i in indices])


def hide(group):
    for sketch in group.Group:
        sketch.Visibility = False
    group.Visibility = False


def sketch_state(sketch):
    return {
        "placement": [list(sketch.Placement.Base), list(sketch.Placement.Rotation.Q)],
        "lines": [
            [list(g.StartPoint), list(g.EndPoint), sketch.getConstruction(i)]
            for i, g in enumerate(sketch.Geometry)
        ],
        "constraints": [[c.Type, c.First] for c in sketch.Constraints],
        "visible": sketch.Visibility,
        "shape_edges": len(sketch.Shape.Edges),
    }


def summarize(samples):
    ordered = sorted(samples)
    return {
        "n": len(ordered),
        "median_ms": round(median(ordered), 4),
        "min_ms": round(ordered[0], 4),
        "max_ms": round(ordered[-1], 4),
    }


def bench_recompute(doc):
    modes = {}
    for mode in ("clean", "all_touched"):
        samples = []
        counts = set()
        for i in range(21):
            if mode == "all_touched":
                for obj in doc.Objects:
                    obj.touch()
            start = perf_counter_ns()
            count = doc.recompute()
            elapsed = (perf_counter_ns() - start) / 1e6
            if i:
                samples.append(elapsed)
                counts.add(count)
        modes[mode] = dict(summarize(samples), objects_recomputed=sorted(counts))
    assert modes["clean"]["objects_recomputed"] == [0], modes
    assert modes["all_touched"]["objects_recomputed"][0] > 0, modes
    return modes


def bench_add(doc):
    """Time one Block-constrained construction line, on the otherwise clean 40-board doc."""
    group = doc.addObject("App::DocumentObjectGroup", "Guides")
    results = {}
    for count in (0, 12, 48):
        sketch = guide_sketch(doc, group, PLANES[0])
        if count:
            add_guides(sketch, 0, count)
        hide(group)
        doc.recompute()
        before = sketch_state(sketch)
        times = []
        recomputed = set()
        for i in range(31):
            start = perf_counter_ns()
            doc.openTransaction("Add guide")
            add_guides(sketch, count, 1)
            n = doc.recompute()
            doc.commitTransaction()
            elapsed = (perf_counter_ns() - start) / 1e6
            assert sketch.GeometryCount == count + 1 and sketch.FullyConstrained
            assert sketch.getConstruction(count) and not sketch.Shape.Edges
            doc.undo()
            doc.recompute()
            assert sketch_state(sketch) == before and not group.Visibility
            if i:
                times.append(elapsed)
                recomputed.add(n)
        results[str(count)] = dict(summarize(times), objects_recomputed=sorted(recomputed),
                                   undo_round_trips=31)
        doc.removeObject(sketch.Name)
        doc.recompute()
    doc.removeObject(group.Name)
    return results


def glb_nodes(path):
    with path.open("rb") as f:
        magic, version, _length, json_length, chunk_type = struct.unpack("<4sIII4s", f.read(20))
        assert (magic, version, chunk_type) == (b"glTF", 2, b"JSON")
        return sorted(node["name"] for node in json.loads(f.read(json_length))["nodes"])


def outputs(session, folder, drawing_python):
    session.export(folder)
    session.write_views(folder)
    session.save(folder)
    subprocess.run([drawing_python, str(REPO / "worker/drawing.py"), str(folder), session.path], check=True)
    names = ("bodies.json", "views.json", "drawing.svg", "cutlist.csv", "model.glb")
    files = {name: (folder / name).read_bytes() for name in names}
    # The second save advances the revision, which appears twice in the SVG title block.
    files["drawing.svg"], count = re.subn(rb"(revision )\d+", rb"\g<1>REV", files["drawing.svg"], flags=re.I)
    assert count == 2
    return files


def bench_model(drawing_python):
    folders = {name: OUT / name for name in ("boards", "guides")}
    for folder in folders.values():
        folder.mkdir()
    s = Session(str(folders["boards"] / "model.FCStd"), fresh=True)
    ops = [op for i in range(40) for op in board_ops(
        500, rid=f"r{i + 1}", bid=f"b{i + 1}", origin=(550 * (i % 8), 140 * (i // 8), 0)
    )]
    s.sync(ops)
    bodies = s.model.bodies()
    assert len(bodies) == 40 and all(e["status"] == "ok" for e in s.status())
    assert all(s.model.world_shape(obj).Volume > 0 for obj in bodies.values())
    doc = s.doc
    without = outputs(s, folders["boards"], drawing_python)
    additions = bench_add(doc)

    group = doc.addObject("App::DocumentObjectGroup", "Guides")
    for plane in PLANES:
        sketch = guide_sketch(doc, group, plane)
        add_guides(sketch, 0, 24)
    hide(group)
    doc.recompute()
    states = {sketch.Name: sketch_state(sketch) for sketch in group.Group}
    assert all(sketch.FullyConstrained and not sketch.Shape.Edges for sketch in group.Group)
    s.path = str(folders["guides"] / "model.FCStd")
    s.glb_dirty = True
    with_guides = outputs(s, folders["guides"], drawing_python)
    s.close()
    assert without == with_guides, [name for name in without if without[name] != with_guides[name]]
    nodes = glb_nodes(folders["guides"] / "model.glb")
    assert nodes == sorted(bodies)
    # Reopen both saved files. Hide state in GuiDocument.xml is what FreeCAD's GUI reads.
    models = {name: Session(str(folder / "model.FCStd")) for name, folder in folders.items()}
    try:
        reopened = models["guides"].doc.getObject("Guides")
        assert not reopened.Visibility
        assert {sk.Name: sketch_state(sk) for sk in reopened.Group} == states
        with ZipFile(models["guides"].path) as z:
            gui = ElementTree.fromstring(z.read("GuiDocument.xml"))
            hidden = {vp.get("name") for vp in gui.iter("ViewProvider")
                      if vp.find('./Properties/Property[@name="Visibility"]/Bool').get("value") == "false"}
        assert (set(states) | {"Guides"}) <= hidden
        # Alternate the order between the two pairs to limit systematic timing drift.
        timings = {"boards": [], "guides": []}
        for order in (("boards", "guides"), ("guides", "boards")):
            for name in order:
                timings[name].append(bench_recompute(models[name].doc))
        return {
            "add": additions,
            "recompute": timings,
            "bytes": {name: Path(model.path).stat().st_size for name, model in models.items()},
            "document_objects": {name: len(model.doc.Objects) for name, model in models.items()},
            "reopened_guide_lines": sum(len(state["lines"]) for state in states.values()),
            "gui_hidden_objects": sorted((set(states) | {"Guides"}) & hidden),
            "matching_outputs": list(without),
            "glb_nodes": len(nodes),
            "board_features": sorted({(obj.TypeId, obj.Tip.TypeId)
                                      for obj in models["boards"].model.bodies().values()}),
        }
    finally:
        for model in models.values():
            model.close()


def try_external(sketch, source, subelement):
    before = len(sketch.ExternalGeo)
    try:
        sketch.addExternal(source.Name, subelement)
    except ValueError as e:
        return str(e)
    return f"added {len(sketch.ExternalGeo) - before} projected element(s)"


def rectangle(sketch):
    points = [V(10, 20, 0), V(90, 20, 0), V(90, 70, 0), V(10, 70, 0)]
    sketch.addGeometry([Part.LineSegment(points[i], points[(i + 1) % 4]) for i in range(4)], False)
    sketch.addConstraint([
        *(Constraint("Coincident", i, 2, (i + 1) % 4, 1) for i in range(4)),
        Constraint("Horizontal", 0), Constraint("Horizontal", 2),
        Constraint("Vertical", 1), Constraint("Vertical", 3),
        Constraint("DistanceX", 0, 1, 10.0),
        Constraint("Distance", 0, 80.0), Constraint("Distance", 1, 50.0),
        Constraint("PointOnObject", 0, 1, -3),  # first projected line in this fixture
    ])


def link_state(sketch, solid):
    return {
        "references": [[obj.Name, list(subs)] for obj, subs in sketch.ExternalGeometry],
        "projected_y": [g.StartPoint.y for g in sketch.ExternalGeo[2:]],
        "sketch_status": sketch.getStatusString(),
        "profile_y": round(sketch.Geometry[0].StartPoint.y, 6),
        "fully_constrained": sketch.FullyConstrained,
        "solid_status": solid.getStatusString(),
        "solid_y": None if solid.Shape.isNull() else round(solid.Shape.BoundBox.YMin, 6),
        "solid_volume": None if solid.Shape.isNull() else round(solid.Shape.Volume, 6),
    }


def bench_links():
    doc = App.newDocument("GuideLinks")
    doc.UndoMode = 1
    group = doc.addObject("App::DocumentObjectGroup", "Guides")
    construction = guide_sketch(doc, group, PLANES[0])
    add_guides(construction, 0, 1)
    source = guide_sketch(doc, group, PLANES[0])
    source.addGeometry([line(20), line(80)], False)
    datum = source.addConstraint(Constraint("DistanceY", 0, 1, 20.0))
    source.addConstraint([Constraint("Horizontal", 0), Constraint("Block", 1)])
    hide(group)
    body = doc.addObject("PartDesign::Body", "Board")
    flat = doc.addObject("Sketcher::SketchObject", "ExtrusionProfile")
    profile = body.newObject("Sketcher::SketchObject", "PadProfile")
    doc.recompute()
    assert not construction.Shape.Edges and len(source.Shape.Edges) == 2
    link_attempts = {
        "construction_edge_top_level": try_external(flat, construction, "Edge1"),
        "defining_edge_direct_to_body": try_external(profile, source, "Edge1"),
        "defining_edge_top_level": try_external(flat, source, "Edge1"),
    }
    assert not any(obj == construction for obj, _ in flat.ExternalGeometry)
    assert not profile.ExternalGeometry and len(flat.ExternalGeo) == 3

    binder = body.newObject("PartDesign::SubShapeBinder", "GuideBinder")
    binder.Support = [(source, ["Edge1"])]
    doc.recompute()
    link_attempts["defining_edge_via_binder"] = try_external(profile, binder, "Edge1")
    assert len(profile.ExternalGeo) == 3
    rectangle(flat)
    rectangle(profile)
    extrusion = doc.addObject("Part::Extrusion", "BoardExtrusion")
    extrusion.Base = flat
    extrusion.Dir = V(0, 0, 1)
    extrusion.LengthFwd = 18
    extrusion.Solid = True
    pad = body.newObject("PartDesign::Pad", "Pad")
    pad.Profile = profile
    pad.Length = 18
    doc.recompute()

    names = [obj.Name for obj in (source, binder, flat, extrusion, profile, pad)]

    def snapshot(model):
        src, proxy, flat_sketch, extruded, pad_sketch, padded = [model.getObject(name) for name in names]
        return {
            "source_edges_y": [e.Vertexes[0].Point.y for e in src.Shape.Edges],
            "binder_status": proxy.getStatusString(),
            "binder_support": [[obj.Name, list(subs)] for obj, subs in proxy.Support],
            "extrusion": link_state(flat_sketch, extruded),
            "pad": link_state(pad_sketch, padded),
        }

    def reopen(label):
        path = str(OUT / (label + ".FCStd"))
        doc.saveCopy(path)
        reopened = App.openDocument(path)
        try:
            for obj in reopened.Objects:
                obj.touch()
            reopened.recompute()
            return snapshot(reopened)
        finally:
            App.closeDocument(reopened.Name)
            App.setActiveDocument(doc.Name)

    def require_solids(state, y):
        for kind in ("extrusion", "pad"):
            entry = state[kind]
            assert (entry["projected_y"], entry["profile_y"], entry["solid_y"], entry["solid_volume"],
                    entry["fully_constrained"], entry["sketch_status"], entry["solid_status"]) == (
                [y], y, y, 72000.0, True, "Valid", "Valid"
            ), state

    doc.clearUndos()
    before = snapshot(doc)
    require_solids(before, 20)
    doc.openTransaction("Move guide")
    source.setDatum(datum, 35.0)
    doc.recompute()
    doc.commitTransaction()
    moved = snapshot(doc)
    require_solids(moved, 35)
    doc.undo()
    doc.recompute()
    undo_move = snapshot(doc)
    assert undo_move == before, (before, undo_move)

    doc.openTransaction("Delete referenced guide")
    source.delGeometry(0)
    doc.recompute()
    doc.commitTransaction()
    deleted = snapshot(doc)
    assert deleted["source_edges_y"] == [80.0], deleted
    require_solids(deleted, 20)
    assert all(not deleted[kind]["references"] for kind in ("extrusion", "pad")), deleted
    reopened_deleted = reopen("orphaned-links")
    doc.undo()
    doc.recompute()
    undo_delete = snapshot(doc)
    assert undo_delete == before, (before, undo_delete)
    reopened_restored = reopen("restored-links")
    App.closeDocument(doc.Name)
    return {"attempts": link_attempts, "before": before, "moved": moved, "undo_move": undo_move,
            "deleted": deleted, "reopened_deleted": reopened_deleted,
            "undo_delete": undo_delete, "reopened_restored": reopened_restored}


try:
    assert App.Version()[:3] == ["1", "1", "4"], App.Version()
    results = {
        "version": App.Version(),
        "host": [platform.machine(), platform.mac_ver()[0], os.cpu_count()],
        "model": bench_model(os.environ["GUIDE_PROBE_DRAWING_PYTHON"]),
        "links": bench_links(),
    }
    (OUT / "results.json").write_text(json.dumps(results, indent=2) + "\n")
except Exception:
    traceback.print_exc()
    raise

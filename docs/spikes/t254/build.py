"""Run the headless H314 comparisons with run.sh."""
import hashlib
import os
from pathlib import Path
from statistics import median
import sys
from time import perf_counter
import traceback
from zipfile import ZipFile
from xml.etree import ElementTree as ET

sys.path.insert(0, os.environ["NAPKIN_STRUCTURE_SOURCE"])
from structures import (
    App, ORIGINALS, OUT, Part, Replay, V, bounds, build_native, checked_solids, equivalent,
    open_original, save_reopen, today_replay,
)
from export import add_drawing_page
import Import
import TechDraw
from features import benchmark_build, booleans, cross_cut, fit_and_stop, mirror_body


def table(headers, rows):
    return "\n".join(
        ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
        + ["| " + " | ".join(map(str, row)) + " |" for row in rows]
    )


def dirty_recompute(doc):
    # FreeCAD's force argument bypasses the skip-recompute switch. Clean objects still need touch().
    for obj in doc.Objects:
        if hasattr(obj, "Shape") and not obj.TypeId.startswith("App::"):
            obj.touch()
    doc.recompute(None, True)


def median_ms(operation, samples=7):
    times = []
    for i in range(samples + 1):
        start = perf_counter()
        operation(i)
        if i:
            times.append((perf_counter() - start) * 1000)
    return f"{median(times):.2f}"


def xml_count(path):
    with ZipFile(path) as archive:
        return len(ET.fromstring(archive.read("Document.xml")).findall("./Objects/Object"))


def exports(doc, objects, name):
    step = OUT / (name + ".step")
    Import.export(objects, str(step))
    imported = Part.read(str(step))
    result = checked_solids(objects)
    assert imported.isValid()
    assert len(result) == len(imported.Solids)
    assert abs(imported.Volume - sum(s.Volume for s in result)) < 1e-3
    world = Part.makeCompound(result)
    direct = bounds(world) == bounds(imported)
    if not direct:
        print(f"{name} direct STEP bounds: {bounds(imported)}; world: {bounds(world)}", flush=True)
        # Export evaluated world geometry if the assembly writer drops the array placement.
        world.exportStep(str(OUT / (name + "-world.step")))
        imported = Part.read(str(OUT / (name + "-world.step")))
    assert sorted(bounds(s) for s in imported.Solids) == sorted(bounds(s) for s in result)
    _, views = add_drawing_page(doc, objects)
    for view in views.values():
        view.Scale = 0.02
    doc.recompute(None, True)
    edges = []
    for view in views.values():
        svg = TechDraw.viewPartAsSvg(view)
        assert any(tag in svg for tag in ("<path", "<circle", "<ellipse", "<line")), (name, view.Name, svg[:200])
        (OUT / f"{name}-{view.Name}.svg").write_text(svg)
        edges.append(len(view.getVisibleEdges()))
    assert all(edges)
    return f"{len(imported.Solids)} ({'direct' if direct else 'world fallback'})", "/".join(map(str, edges))


def inventory(spec):
    doc, objects = open_original("Today")
    doc.recompute(None, True)
    expected = checked_solids(objects)
    assert len(expected) == 2 * spec.count
    App.closeDocument(doc.Name)
    doc, objects = today_replay()
    assert len(checked_solids(objects)) == len(expected)
    equivalent(checked_solids(objects), expected)
    App.closeDocument(doc.Name)
    rows = []
    for name in ("William", "Today", "A", "B", "B separate"):
        if name in ORIGINALS:
            doc, objects = open_original(name)
            count = xml_count(ORIGINALS[name])
        else:
            doc, row = build_native(name[0], spec, separate=name == "B separate")
            doc, row = save_reopen(doc, name, row)
            objects = [row]
            count = xml_count(OUT / (name + ".FCStd"))
        doc.recompute(None, True)
        found = checked_solids(objects)
        if name != "William":
            assert len(found) == spec.count * (1 if name == "B" else 2)
            equivalent(found, expected)
        assert len(doc.Objects) == count
        step, drawing = exports(doc, objects, name)
        rows.append((name, count, len(found), step, drawing))
        App.closeDocument(doc.Name)
    print(table(("Model", "Saved objects", "Solids", "STEP solids", "TechDraw edges F/T/R/I"), rows), flush=True)
    return rows


def row_timing(spec):
    rows = []
    for count in (8, 40):
        for form in ("William", "Today", "A", "B", "B separate"):
            if form == "William":
                doc, objs = open_original(form)
                pattern = doc.LinearPattern
                pitch = pattern.Length.Value / (pattern.Occurrences - 1)
                pattern.Occurrences = count
                pattern.Length = pitch * (count - 1)
            elif form == "Today":
                doc, objs = today_replay(count)
            else:
                doc, row = build_native(form[0], spec, count, separate=form == "B separate")
                objs = [row]
            doc.recompute(None, True)
            found = checked_solids(objs)
            wanted = count * (2 if form in ("Today", "A", "B separate") else 1)
            assert len(found) == wanted, (form, count, len(found))
            timing = median_ms(lambda _: dirty_recompute(doc))
            rows.append((form, count, len(doc.Objects), timing))
            print(rows[-1], flush=True)
            App.closeDocument(doc.Name)
    return rows


def capabilities():
    rows = []
    for mode in ("ShapeBinder", "SubShapeBinder", "Copy"):
        rows.append((f"Cross-board, {mode}", cross_cut(mode)))
    rows.append(("Whole-board mirror", mirror_body()))
    rows.append(("Parallel fit and tied cut", fit_and_stop()))
    rows.append(("Angled fit", fit_and_stop(angled=True)))
    for form in ("A", "B"):
        for op in ("Union", "Subtract", "Intersect"):
            rows.append((f"{form}, {op}", booleans(form, op)))
        rows.append((f"{form}, disjoint Union", booleans(form, "Union", overlap=False)))
    return rows


def feature_timing():
    rows = []
    for long_chain, label in ((False, "48-hole run"), (True, "20 alternating edits")):
        for native in (False, True):
            doc, board = benchmark_build(native, long_chain)
            full = median_ms(lambda _: dirty_recompute(doc))
            rows.append((label, "B" if native else "Today", len(doc.Objects), full))
            App.closeDocument(doc.Name)
    return rows


def placed_step(spec):
    """Test whether a standard App::Part preserves the row origin in FreeCAD's assembly STEP."""
    rows = []
    for form in ("A", "B"):
        doc, row = build_native(form, spec)
        parent = doc.addObject("App::Part", "PlacedRow")
        parent.Label = "Placed board row"
        parent.addObject(row.Base)
        parent.addObject(row)
        parent.Placement = row.Placement
        row.Placement = App.Placement()
        doc, parent = save_reopen(doc, f"{form}-placed-row", parent)
        expected = sorted(bounds(shape) for shape in checked_solids([parent]))
        path = OUT / f"{form}-placed-row.step"
        Import.export([parent], str(path))
        actual = sorted(bounds(shape) for shape in Part.read(str(path)).Solids)
        rows.append((form, "Preserved all world-space bounds" if actual == expected else "Lost world-space placement"))
        App.closeDocument(doc.Name)
    return rows


def main():
    assert tuple(App.Version()[:3]) == ("1", "1", "4"), App.Version()
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetUnsigned("CountBackupFiles", 0)
    before = {name: hashlib.sha256(p.read_bytes()).hexdigest() for name, p in ORIGINALS.items()}
    spec = Replay.read()
    models = inventory(spec)
    timings = row_timing(spec)
    tested = capabilities()
    wrapped_step = placed_step(spec)
    benchmarks = feature_timing()
    assert before == {name: hashlib.sha256(p.read_bytes()).hexdigest() for name, p in ORIGINALS.items()}
    sections = [
        table(("Model", "Saved objects", "Solids", "STEP solids", "TechDraw edges F/T/R/I"), models),
        table(("Model", "Stations", "Objects", "Forced recompute, ms"), timings),
        table(("Model", "Assembly STEP with a placed App::Part around an origin-local array"), wrapped_step),
        table(("Capability", "Observed after save and reopen"), tested),
        table(("Fixture", "Model", "Objects", "Forced recompute, ms"), benchmarks),
        "\n".join(f"- {name} source SHA-256 `{digest}`" for name, digest in before.items()),
    ]
    (OUT / "tables.md").write_text("\n\n".join(sections) + "\n")
    print("STRUCTURE TRIAL PASSED", flush=True)


try:
    main()
except Exception:
    traceback.print_exc()

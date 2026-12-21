"""T191: a bookcase's shop files must agree with its native FreeCAD solids."""
from collections import Counter, defaultdict
import csv
import json
import math
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import time
import traceback
import xml.etree.ElementTree as ET

import FreeCAD as App
from export import write_glb
import materials as wood
from scenario.context import face
from session import Session

from test_link import FC, run_with_timeout


WORKER = Path(__file__).resolve().parents[1]
NS = {"svg": "http://www.w3.org/2000/svg"}
LEFT, RIGHT, TOP, BOTTOM, SHELF, COPY, BACK = [f"b{i}_{i:032x}" for i in range(1, 8)]
BOARD_IDS = (LEFT, RIGHT, TOP, BOTTOM, SHELF, COPY, BACK)
SHORT = dict(zip(BOARD_IDS, (f"b{i}" for i in range(1, 8))))


def board(bid, origin, footprint, height):
    rect = "profile_" + SHORT[bid]
    return [
        dict(id=rect, type="rect", plane=dict(origin=origin, normal=[0, 0, 1]), size=footprint),
        dict(id="extrude_" + SHORT[bid], type="new_board", target=dict(rect=rect), body=bid, distance=height),
    ]


def build(session):
    stages = [
        board(LEFT, [0, 0, 0], [19, 297], 731),
        board(RIGHT, [595, 0, 0], [19, 297], 731),
        board(TOP, [19, 8, 712], [576, 271], 19),
        board(BOTTOM, [19, 0, 0], [576, 282], 19),
        board(SHELF, [19, 5, 241], [576, 264], 19),
        [dict(id="shelf_component", type="make_component", body=SHELF, name="Fixed Shelf"),
         dict(id="shelf_copy", type="move", targets=[SHELF], vector=[0, 0, 224], copy=True, new_ids=[COPY])],
        board(BACK, [19, 285, 19], [576, 12], 693),
        [dict(id="pin_profile", type="circle", plane={"on": face(LEFT, (1, 0, 0), (19, 45, 112))}, radius=3),
         dict(id="pin_cut", type="push_pull", target=dict(rect="pin_profile"), distance=-12),
         dict(id="pin_row", type="move", targets=[], cut=dict(body=LEFT, op="pin_cut"),
              vector=[0, 0, 32], copy=True, count=4, divide=False)],
        [dict(id="oak_carcass", type="set_material", targets=[LEFT, RIGHT, TOP, BOTTOM, SHELF], material="white-oak"),
         dict(id="birch_back", type="set_material", targets=[BACK], material="yellow-birch"),
         dict(id="shelf_grain", type="turn_grain", targets=[COPY]),
         dict(id="back_grain", type="turn_grain", targets=[BACK]),
         dict(id="hide_bottom", type="hide", targets=[BOTTOM], hidden=True)],
    ]
    ops = []
    sync_ms = 0
    for stage in stages:
        ops.extend(stage)
        _, ms = session.sync(ops)
        sync_ms += ms
    return sync_ms


def bbox(box):
    return [box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax]


def native_boards(model):
    result = {}
    for bid, obj in model.bodies().items():
        linked = obj.TypeId == "App::Link"
        definition = obj.LinkedObject if linked else obj
        shape = model.world_shape(obj)
        box = definition.Tip.Shape.BoundBox
        result[bid] = dict(
            component=definition.ComponentName if linked else None,
            size=sorted(round(length, 2) for length in (box.XLength, box.YLength, box.ZLength)),
            material=definition.SSMaterial, card=definition.Tip.ShapeMaterial.Name,
            hidden=obj.SSHidden, grain=list(obj.Placement.Rotation.multVec(definition.SSGrain)),
            box=bbox(shape.BoundBox), volume=shape.Volume,
        )
    return result


def check_cutlist(check, output, boards, library):
    with (output / "cutlist.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    pv_path = output / "part_views.json"
    part_views = json.loads(pv_path.read_text(encoding="utf-8")) if pv_path.exists() else {}
    groups = defaultdict(list)
    for bid, board in boards.items():
        norm_size = tuple(sorted(round(float(v), 2) for v in board["size"]))
        pv = part_views.get(SHORT[bid])
        sig = pv.get("shape_sig", "") if isinstance(pv, dict) else ""
        groups[board["component"] or None, norm_size, board["material"], sig].append(SHORT[bid])
    row_ids = [row["ids"].split() for row in rows]
    check("cut list: every board in exactly one row",
          Counter(bid for ids in row_ids for bid in ids) == Counter(SHORT.values()), row_ids)
    check("cut list: rows group by component, size and material",
          Counter((row["part"] if boards[next(k for k, v in SHORT.items() if v == ids[0])]["component"] else None,
                   frozenset(ids)) for row, ids in zip(rows, row_ids))
          == Counter((part, frozenset(ids)) for (part, _, _, _), ids in groups.items()), rows)
    check("cut list: quantities equal the number of model boards in each row",
          sorted(int(row["qty"]) for row in rows) == sorted(map(len, groups.values()))
          and all(int(row["qty"]) == len(ids) for row, ids in zip(rows, row_ids)), rows)
    by_short = {SHORT[bid]: board for bid, board in boards.items()}
    check("cut list: finished thickness, width and length equal the model",
          all([float(row[key]) for key in ("thickness", "width", "length")] == by_short[bid]["size"]
              for row, ids in zip(rows, row_ids) for bid in ids if bid in by_short), rows)
    check("cut list: materials use the library names",
          all(row["material"] == library[by_short[bid]["material"]]["name"]
              for row, ids in zip(rows, row_ids) for bid in ids if bid in by_short), rows)
    check("cut list: the hidden board stays in the list",
          {bid for ids in row_ids for bid in ids if bid in by_short and by_short[bid]["hidden"]}
          == {SHORT[BOTTOM]}, row_ids)


def drawing_python():
    """Prefer FreeCAD's own python (with PySide6/QtSvg), matching viewport/main.gd and test_drawing.py."""
    candidates = [
        Path(sys.executable).parent / "python",
        Path(App.getHomePath()) / "bin" / "python",
        Path(FC).parent / "python",
    ]
    real_fc = os.environ.get("NAPKIN_REAL_FREECAD", "")
    if real_fc:
        candidates.append(Path(real_fc).parent / "python")
    candidates.append(Path("/Applications/FreeCAD.app/Contents/Resources/bin/python"))
    for cand in candidates:
        if cand.is_file():
            return str(cand)
    return "python3"


def compose_drawing(output, model_path, python=None):
    try:
        result = run_with_timeout([python or drawing_python(), str(WORKER / "drawing.py"),
                                   str(output), str(model_path)],
                                  capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as error:
        return False, getattr(error, "stderr", None) or str(error)
    return result.returncode == 0, result.stderr


def png_dimensions(data):
    if len(data) < 24 or not data.startswith(b"\x89PNG\r\n\x1a\n") or data[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", data[16:24])


def check_drawing(check, output, boards, box):
    try:
        svg = ET.parse(output / "drawing.svg")
    except (OSError, ET.ParseError) as error:
        check("drawing: SVG exists and parses", False, error)
        return
    check("drawing: SVG exists and parses", svg.getroot().tag == f"{{{NS['svg']}}}svg")
    dims = [float(label.text) for label in svg.findall(".//svg:text[@class='dt']", NS)]
    check("drawing: dimension texts show the model's width, height and depth",
          dims == [box.XLength, box.ZLength, box.YLength, box.YLength], dims)
    labels = " ".join(label.text or "" for label in svg.findall(".//svg:text[@class='td']", NS))
    drawn_ids = set(re.findall(r"\bb\d+\b", labels))
    check("drawing: every board has a short ID, even the hidden one",
          drawn_ids == set(SHORT.values()) and all(bid not in labels for bid in boards), drawn_ids)
    centered = svg.findall(".//svg:text[@text-anchor='middle']", NS)
    check("drawing: centered SVG labels specify explicit font-size for QtSvg",
          bool(centered) and all(el.get("font-size") for el in centered),
          [(el.text, el.get("font-size")) for el in centered if not el.get("font-size")])
    pdf, png = output / "drawing.pdf", output / "drawing.png"
    pdf_bytes = pdf.read_bytes() if pdf.is_file() else b""
    png_bytes = png.read_bytes() if png.is_file() else b""
    png_size = png_dimensions(png_bytes)
    expected_png = (2400, round(2400 * 215.9 / 279.4))   # Letter, landscape (D-new-1 replaced A3)
    check("drawing: PDF and PNG are rendered with valid headers and dimensions",
          pdf.is_file() and png.is_file()
          and pdf_bytes.startswith(b"%PDF-") and b"%%EOF" in pdf_bytes and len(pdf_bytes) > 1000
          and png_size == expected_png and len(png_bytes) > 1000,
          (pdf.is_file(), len(pdf_bytes), pdf_bytes[:8], png.is_file(), len(png_bytes), png_size))


def check_views(check, output, boards, box, library):
    entries = json.loads((output / "bodies.json").read_text())
    check("bodies.json: every board appears once", Counter(entry["id"] for entry in entries) == Counter(boards.keys()))
    check("bodies.json: geometry, material, grain, component and visibility agree with the model",
          all(entry["size"] == board["size"] and entry["material"] == board["material"]
              and entry["hidden"] == board["hidden"] and entry["component"] == board["component"]
              and entry["color"] == library[board["material"]]["color"]
              and (entry["id"] not in (SHELF, COPY, BACK) or entry["grain"] == board["grain"])
              and math.isclose(entry["volume_mm3"], board["volume"], abs_tol=0.05)
              and all(math.isclose(a, b, abs_tol=1e-6) for a, b in zip(entry["world_bbox"], board["box"], strict=True))
              for entry in entries if (board := boards.get(entry["id"]))), entries)
    views = json.loads((output / "views.json").read_text())
    fragments = {view: ET.fromstring(svg) for view, svg in views.items()}
    paths = {view: [node.get("d", "") for node in fragment.iter() if node.tag.endswith("path")]
             for view, fragment in fragments.items()}
    check("views.json: all four FreeCAD projections contain geometry",
          set(paths) == {"Front", "Top", "Right", "Iso"} and all(map(any, paths.values())), views.keys())
    # TechDraw's SVGs carry projected paths, while bodies.json carries board IDs and materials.
    for view, sizes in {"Front": (box.XLength, box.ZLength), "Top": (box.XLength, box.YLength),
                        "Right": (box.YLength, box.ZLength)}.items():
        points = [tuple(map(float, point)) for path in paths.get(view, ())
                  for point in re.findall(r"[ML]\s*(-?[\d.]+)\s*,?\s+(-?[\d.]+)", path)]
        spans = tuple(max(axis) - min(axis) for axis in zip(*points))
        check(f"views.json: {view} projection spans the model",
              len(spans) == 2 and all(math.isclose(a, b, abs_tol=0.1) for a, b in zip(spans, sizes)), spans)


def read_glb(path):
    with path.open("rb") as stream:
        header = struct.unpack("<4sII", stream.read(12))
        json_size, json_tag = struct.unpack("<I4s", stream.read(8))
        scene = json.loads(stream.read(json_size))
        bin_size, bin_tag = struct.unpack("<I4s", stream.read(8))
        binary = stream.read(bin_size)
        if (header != (b"glTF", 2, stream.tell()) or stream.read(1) or len(binary) != bin_size
                or (json_tag, bin_tag) != (b"JSON", b"BIN\0")):
            raise ValueError("GLB header or chunk length is invalid")
    return scene, binary


def glb_geometry(scene, data, primitive):
    positions = scene["accessors"][primitive["attributes"]["POSITION"]]
    view = scene["bufferViews"][positions["bufferView"]]
    start = view.get("byteOffset", 0) + positions.get("byteOffset", 0)
    vertices = [App.Vector(x * 1000, -z * 1000, y * 1000)
                for x, y, z in struct.iter_unpack("<3f", data[start:start + 12 * positions["count"]])]
    origin = vertices[0]
    local = [vertex - origin for vertex in vertices]
    volume = math.fsum(p.dot(q.cross(r)) for p, q, r in zip(local[::3], local[1::3], local[2::3], strict=True)) / 6
    axes = list(zip(*map(tuple, vertices)))
    return volume, [min(axis) for axis in axes] + [max(axis) for axis in axes]


def check_glb(check, output, boards, library):
    scene, data = read_glb(output / "bookcase.glb")
    nodes = [scene["nodes"][i] for i in scene["scenes"][scene["scene"]]["nodes"]]
    visible = {bid: board for bid, board in boards.items() if not board["hidden"]}
    check("glb: each visible board appears once and the hidden one is omitted",
          Counter(node["extras"]["body_id"] for node in nodes) == Counter(visible.keys()),
          [node["name"] for node in nodes])
    volumes, bounds, colors = {}, {}, {}
    for node in nodes:
        bid = node["extras"]["body_id"]
        primitive, = scene["meshes"][node["mesh"]]["primitives"]
        volumes[bid], bounds[bid] = glb_geometry(scene, data, primitive)
        material = scene["materials"][primitive["material"]]
        colors[bid] = (material["name"], material["pbrMetallicRoughness"]["baseColorFactor"])
    check("glb: mesh volumes within 1% of the native solids",
          all(math.isclose(volumes.get(bid, 0), board["volume"], rel_tol=0.01)
              for bid, board in visible.items()), volumes)
    check("glb: position bounds match the native solids",
          all(bid in bounds and all(math.isclose(a, b, abs_tol=0.1) for a, b in zip(bounds[bid], board["box"]))
              for bid, board in visible.items()), bounds)
    check("glb: each mesh uses its library material colour",
          all(colors.get(bid) == (board["material"], library[board["material"]]["color"] + [1])
              for bid, board in visible.items()), colors)


def check_library(check, output, library):
    textures = WORKER.parent / "materials" / "textures"
    install_dir = output / "Material"
    count = wood.install(install_dir, textures)
    cards = install_dir / "Napkin"
    check("materials: installs every card and leaves current files alone on retry",
          set(library) == wood.SPECIES.keys()
          and count >= len(library) == len(list(cards.glob("*.FCMat")))
          and wood.install(install_dir, textures) == 0, count)
    for key, material in library.items():
        texture = cards / "textures" / material["texture"]
        text = (cards / f"{material['name']}.FCMat").read_text()
        rgb = ", ".join(f"{channel:.4f}" for channel in material["color"])
        check(f"materials: {key} card reads back with library identity and appearance",
              text == wood.card_text(key, str(texture)) and f'UUID: "{material["uuid"]}"' in text
              and f'Name: "{material["name"]}"' in text and f'DiffuseColor: "({rgb}, 1.0)"' in text
              and texture.is_file() and (texture.parent / material["end_texture"]).is_file())


def check_bookcase(check, testdir, started):
    with tempfile.TemporaryDirectory(prefix="bookcase-", dir=testdir) as folder:
        output = Path(folder)
        path = str(output / "bookcase.FCStd")
        library = {material["key"]: material for material in wood.library()}
        session = Session(path, fresh=True)
        try:
            build(session)
            bad = [status for status in session.status() if status["status"] != "ok"]
            model = session.model
            check("model: every construction op is accepted and all seven boards exist",
                  not bad and set(model.bodies()) == set(BOARD_IDS), bad)
            if bad or set(model.bodies()) != set(BOARD_IDS):
                return
            boards = native_boards(model)
            check("model: oak carcass and birch back have their native material cards",
                  all(board["material"] == ("yellow-birch" if bid == BACK else "white-oak")
                      and board["card"] == library[board["material"]]["name"] for bid, board in boards.items()))
            check("model: shelves share a definition and both it and the back have custom grain",
                  model.body(SHELF).LinkedObject == model.body(COPY).LinkedObject
                  and model.body(SHELF).LinkedObject.SSGrain.Length > 0
                  and model.body(BACK).SSGrain.Length > 0)
            cut = model.body(LEFT).Tip
            base_vol = cut.Originals[0].BaseFeature.Shape.Volume
            hole_vol = 5 * math.pi * (3.0 ** 2) * 12.0
            check("model: five round shelf-pin holes are cut by the native array",
                  cut.TypeId == "PartDesign::LinearPattern" and cut.Occurrences == 5
                  and math.isclose(base_vol - cut.Shape.Volume, hole_vol, rel_tol=1e-4))
            box = App.BoundBox()
            for obj in model.bodies().values():
                box.add(model.world_shape(obj).BoundBox)
            print(f"timing: bookcase model {time.perf_counter() - started:.3f} s", flush=True)

            session.export(folder)
            session.write_views(folder)
            session.save(folder)
            stale_before = [name for name in ("drawing.svg", "drawing.pdf", "drawing.png", "cutlist.csv", "status.json")
                            if (output / name).exists()]
            check("drawing: clean directory starts with no stale drawing outputs or status.json",
                  not stale_before, stale_before)
            composed, error = compose_drawing(output, path)
            check("drawing: composer exits successfully", composed, error)
            if composed:
                check_cutlist(check, output, boards, library)
                check_drawing(check, output, boards, box)
            missing = output / "missing-model.FCStd"
            composed, error = compose_drawing(output, missing)
            check("drawing: subprocess failure returns its stderr",
                  not composed and missing.name in str(error), error)
            leftovers = [name for name in ("drawing.svg", "drawing.pdf", "drawing.png", "cutlist.csv")
                         if (output / name).exists()]
            check("drawing: failed missing-journal run removes stale drawing outputs",
                  not leftovers, leftovers)
            check_views(check, output, boards, box, library)
            write_glb(model, str(output / "bookcase.glb"))
            check_glb(check, output, boards, library)
        finally:
            session.close()
        check_library(check, output, library)
        reopened = Session(path)
        try:
            saved = native_boards(reopened.model)
            check("materials: the FreeCAD cards and material keys survive save and reopen",
                  {bid: (board["material"], board["card"]) for bid, board in saved.items()}
                  == {bid: (board["material"], library[board["material"]]["name"]) for bid, board in boards.items()},
                  {bid: (board["material"], board["card"]) for bid, board in saved.items()})
        finally:
            reopened.close()


def run(ctx):
    def check(name, condition, detail=""):
        ctx.check(f"bookcase: {name}", condition, detail)

    started = time.perf_counter()
    try:
        check_bookcase(check, ctx.TESTDIR, started)
    except Exception:
        check("checks ran without an error", False, traceback.format_exc(limit=4))
    finally:
        elapsed = time.perf_counter() - started
        ctx.STEP_MS.append(("bookcase deliverables", round(elapsed * 1000)))
        print(f"timing: bookcase deliverables {elapsed:.3f} s", flush=True)

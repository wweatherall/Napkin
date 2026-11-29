"""Build equivalent rows with FreeCAD 1.1.4 and the existing Napkin worker."""
import os
from pathlib import Path
import sys

import FreeCAD as App
import Part

SOURCE = Path(os.environ["NAPKIN_ARRAY_TRIAL_SOURCE"])
sys.path.insert(0, str(SOURCE.parents[2] / "worker"))
import Draft
from model import Model

V = App.Vector
FORMS = ("Today", "Ortho", "Point", "Path")
STEP = 50
COUNT = 8
VOLUME = 40 * 20 * 12
MEMBER = 3


def placed(vector):
    return App.Placement(vector, App.Rotation())


def points(doc, positions):
    """One native Part point per station; its X/Y/Z remain editable in FreeCAD."""
    stations = doc.addObject("Part::Compound", "Stations")
    stations.Label = "Row stations"
    links = []
    for index, p in enumerate(positions):
        point = doc.addObject("Part::Vertex", "Station")
        point.Label = f"Station {index + 1}"
        point.X, point.Y, point.Z = p.x, p.y, p.z
        point.Visibility = False
        links.append(point)
    stations.Links = links
    stations.Visibility = False
    return stations


def build(form):
    doc = App.newDocument("ArrayTrial")
    model = Model(doc)
    board = model.new_board("B0")
    stock = doc.addObject("Part::Box", "Stock")
    stock.Label = "40 × 20 × 12 mm stock"
    stock.Length, stock.Width, stock.Height = 40, 20, 12
    model.set_tip(board, stock)
    doc.recompute()
    if form == "Today":
        model.op_move({"id": "Row", "targets": ["B0"], "copy": True, "count": COUNT - 1,
                       "vector": [STEP, 0, 0], "new_ids": [f"B{i}" for i in range(1, COUNT)]})
    else:
        # Retain Napkin's native App::Part board definition and editable tip.
        board.Label = "Board definition"
        board.SSRole = "definition"
        if form == "Ortho":
            row = Draft.make_ortho_array(board, v_x=V(STEP, 0, 0), n_x=COUNT, n_y=1, n_z=1, use_link=True)
        elif form == "Point":
            stations = points(doc, [V(i * STEP, 0, 0) for i in range(COUNT)])
            doc.recompute()
            row = Draft.make_point_array(board, stations, use_link=True)
        elif form == "Path":
            path = doc.addObject("Part::Line", "Rail")
            path.Label = "Straight guide"
            path.X2 = STEP * (COUNT - 1)
            path.Z2 = 0
            path.Visibility = False
            doc.recompute()
            row = Draft.make_path_array(board, path, count=COUNT, align=False, use_link=True)
        else:
            raise ValueError(form)
        row.Label = f"{form} link row"
        board.Visibility = False
        row.Visibility = True
        row.ExpandArray = True
    doc.recompute()
    return doc


def row_object(doc, form):
    return doc.getObject({"Today": "Array", "Ortho": "Array", "Point": "PointArray", "Path": "PathArray"}[form])


def member(doc, form, index=MEMBER):
    if form == "Today":
        return Model(doc).body(f"B{index}")
    return row_object(doc, form).ElementList[index]


def solids(objects):
    return [s for obj in objects for s in Part.getShape(obj).Solids]


def read_solids(doc, form):
    objects = list(Model(doc).bodies().values()) if form == "Today" else [row_object(doc, form)]
    return solids(objects)


def bounds(shape):
    box = shape.BoundBox
    return tuple(round(x, 5) for x in (box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax))


def origins(shapes):
    return sorted(bounds(shape)[:3] for shape in shapes)

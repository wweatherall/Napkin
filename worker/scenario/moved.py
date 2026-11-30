"""Transform scenario ops by their declared geometry kinds using a FreeCAD matrix."""
from copy import deepcopy
from functools import lru_cache
import json

import FreeCAD as App

from op_contracts import CONTRACTS_PATH

OBJECT_FIELDS = {
    "Plane": {"on": "FaceRef", "origin": "Point", "normal": "Direction", "xdir": "Direction"},
    "FaceRef": {"normal": "UnitDirection", "point": "Point"},
    "Target": {"face": "FaceRef", "region": "Region"},
    "Region": {"outline": "[Point]", "holes": "[[Point]]", "normal": "UnitDirection"},
    "FacePlane": {"normal": "Direction", "point": "Point"},
    "FitSpec": {"face": "FacePlane"},
}


@lru_cache(maxsize=1)
def load_contracts():
    return json.loads(CONTRACTS_PATH.read_text(encoding="utf-8"))


def transform_point(T, xyz):
    return T.multVec(App.Vector(*xyz))


def transform_direction(T, xyz):
    return T.submatrix(3).multVec(App.Vector(*xyz))


def _transform(value, kind, T):
    if kind == "Point":
        return list(transform_point(T, value))
    if kind in ("Direction", "Displacement", "UnitDirection"):
        direction = transform_direction(T, value)
        if kind == "UnitDirection":
            direction.normalize()
        return list(direction)
    if kind == "Rotation":
        return {
            "axis": _transform(value["axis"], "UnitDirection", T),
            "angle": -value["angle"] if T.determinant() < 0 else value["angle"],
            "center": _transform(value["center"], "Point", T),
        }
    if kind in OBJECT_FIELDS and value is not None:
        fields = OBJECT_FIELDS[kind]
        return {name: _transform(element, fields.get(name), T) for name, element in value.items()}
    if kind and kind.startswith("[") and kind.endswith("]"):
        return [_transform(element, kind[1:-1], T) for element in value]
    return deepcopy(value)


def transform_ops(ops, T):
    """Return new ops under a rigid FreeCAD matrix, including reflections.

    A displacement keeps its magnitude. Unit normals are renormalized after
    the transform. Plane-local values travel with their frame.
    """
    contracts = load_contracts()
    result = []
    for op in ops:
        fields = contracts[op["type"]]["fields"]
        moved = {}
        for name, value in op.items():
            if name in ("id", "type"):
                moved[name] = value
            else:
                spec = fields[name]
                moved[name] = _transform(value, spec.get("movement", spec["kind"]), T)
        result.append(moved)
    return result

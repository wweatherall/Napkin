"""Transform scenario ops by their declared geometry kinds using a FreeCAD matrix."""
from copy import deepcopy
from functools import lru_cache

import FreeCAD as App

from op_contracts import collect_contracts

OBJECT_FIELDS = {
    "Plane": {"on": "FaceRef", "origin": "Point", "normal": "Direction", "xdir": "Direction"},
    "FaceRef": {"normal": "UnitDirection", "point": "Point"},
    "Target": {"face": "FaceRef", "region": "Region"},
    "Region": {"outline": "PointLoop", "holes": "[PointLoop]", "normal": "UnitDirection"},
    "FacePlane": {"normal": "Direction", "point": "Point"},
    "FitSpec": {"face": "FacePlane"},
}


@lru_cache(maxsize=1)
def load_contracts():
    return collect_contracts()


def transform_point(T, xyz):
    return T.multVec(App.Vector(*xyz))


def transform_direction(T, xyz):
    return T.submatrix(3).multVec(App.Vector(*xyz))


def _is_reflection(T):
    return T.determinant() < 0


def _unit(v):
    out = App.Vector(v)
    out.normalize()
    return out


def _neg(v):
    return 0.0 if v == 0 else -v


def _plane_normal(plane):
    raw = plane["on"]["normal"] if "on" in plane else plane["normal"]
    return _unit(App.Vector(*raw))


def _default_plane_x(normal):
    # Matches Model.plane_from() when a plane omits xdir.
    raw = App.Vector(1, 0, 0) if abs(normal.z) > 0.9 else App.Vector(0, 0, 1).cross(normal)
    return _unit(raw - normal * raw.dot(normal))


def _needs_plane_xdir(op, fields):
    if "plane" not in op or "xdir" in op["plane"]:
        return False
    if not any(spec.get("movement") == "PlaneLocal" for spec in fields.values()):
        return False
    # Rectangles with an explicit x ignore plane.xdir for both corner and size;
    # polygons still evaluate a nonzero center in plane_from()'s frame.
    if op.get("x") is not None:
        if op["type"] == "rect":
            return False
        if not any(op.get("center", (0, 0))):
            return False
    return True


def _transform(value, kind, T):
    if kind == "Point":
        return list(transform_point(T, value))
    if kind == "PointLoop":
        points = [_transform(element, "Point", T) for element in value]
        return list(reversed(points)) if _is_reflection(T) else points
    if kind in ("Direction", "Displacement", "UnitDirection"):
        direction = transform_direction(T, value)
        if kind == "UnitDirection":
            direction.normalize()
        return list(direction)
    if kind == "Rotation":
        return {
            "axis": _transform(value["axis"], "UnitDirection", T),
            "angle": _neg(value["angle"]) if _is_reflection(T) else value["angle"],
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
    the transform. Plane-local values travel with their frame; implicit plane
    axes are materialized into plane.xdir when needed, and reflections adjust
    local Y offsets and closed-loop winding to preserve right-handed frames.
    Covers rigid orthogonal transforms only; does not yet map EdgeRef or
    board_apply_step for dress-ups.
    """
    contracts = load_contracts()
    reflected = _is_reflection(T)
    result = []
    for op in ops:
        fields = contracts[op["type"]]["fields"]
        moved = {}
        for name, value in op.items():
            if name in ("id", "type"):
                moved[name] = value
            else:
                spec = fields[name]
                kind = spec.get("movement", spec["kind"])
                if name == "outline" and kind == "[Point]":
                    kind = "PointLoop"
                moved[name] = _transform(value, kind, T)
        if _needs_plane_xdir(op, fields):
            orig_x = _default_plane_x(_plane_normal(op["plane"]))
            moved_x = _unit(transform_direction(T, orig_x))
            moved_n = _plane_normal(moved["plane"])
            default_moved_x = _default_plane_x(moved_n)
            if (moved_x - default_moved_x).Length > 1e-9 or abs(abs(moved_n.z) - 0.9) < 1e-6:
                moved["plane"]["xdir"] = list(moved_x)
        if reflected:
            if "center" in moved and fields.get("center", {}).get("movement") == "PlaneLocal":
                u, v = moved["center"]
                moved["center"] = [u, _neg(v)]
            if "size" in moved and fields.get("corner", {}).get("movement") == "PlaneLocal":
                u, v = moved.get("corner", [0, 0])
                _, h = moved["size"]
                nv = -v - h
                moved["corner"] = [u, 0.0 if nv == 0 else nv]
            if op["type"] == "rotate" and "angle" in moved:
                moved["angle"] = _neg(moved["angle"])
        result.append(moved)
    return result

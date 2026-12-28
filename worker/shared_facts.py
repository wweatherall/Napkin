"""Facts shared with the viewport in hello, with no FreeCAD dependency.

Entry points: FACTS, shared_fact."""
from math import isfinite

# Behaviour stays in code.
FACTS = {
    "display_formats": [
        {
            "id": "ft-in", "label": "Feet and inches (8' 3 1/4\")",
            "unit": "in", "default": "1/16", "precisions": ["1/8", "1/16", "1/32", "1/64"],
        },
        {
            "id": "in-frac", "label": "Inches as fractions (99 1/4\")",
            "unit": "in", "default": "1/16", "precisions": ["1/8", "1/16", "1/32", "1/64"],
        },
        {
            "id": "in-dec", "label": "Inches as decimals (99.25\")",
            "unit": "in", "default": "0.01", "precisions": ["0.1", "0.01", "0.001"],
        },
        {
            "id": "m", "label": "Metric — m",
            "unit": "m", "default": "0.001", "precisions": ["0.1", "0.01", "0.001"],
        },
        {
            "id": "cm", "label": "Metric — cm",
            "unit": "cm", "default": "0.1", "precisions": ["1", "0.1", "0.01"],
        },
        {
            "id": "mm", "label": "Metric — mm",
            "unit": "mm", "default": "0.1", "precisions": ["1", "0.1", "0.01"],
        },
    ],
    # Typed-length forms both sides read (worker/length_input.py, viewport/units.gd; H715): a whole number, a space and a
    # fraction (56 5/16, with or without a unit, after feet too: 4' 8 5/16"); a leading ~ (Napkin's "about") is ignored.
    # 56-5/16 stays 56 minus 5/16 (I35).
    "length_units_mm": {"mm": 1.0, "cm": 10.0, "m": 1000.0, "in": 25.4, "ft": 304.8},
    "length_unit_symbols": {"\"": "in", "'": "ft"},
    "length_functions": ["sqrt", "abs", "sin", "cos", "tan"],
    "length_constants": ["pi", "e"],
    "polygon_sides": {"min": 3, "max": 64},
    "geometry_tolerance_mm": 0.001,
    "region_snap_gap_mm": 0.101,
}


def _validate(facts):
    try:
        for name, kind in (
            ("display_formats", list), ("length_units_mm", dict), ("length_unit_symbols", dict),
            ("length_functions", list), ("length_constants", list), ("polygon_sides", dict),
        ):
            if not isinstance(facts[name], kind):
                raise ValueError(f"invalid {name}")
        for info in facts["display_formats"]:
            if not all(isinstance(info[key], str) for key in ("id", "label", "unit", "default")):
                raise ValueError("invalid display_formats entry")
            if not isinstance(info["precisions"], list):
                raise ValueError("invalid display_formats precisions")
        for key in ("geometry_tolerance_mm", "region_snap_gap_mm"):
            value = facts[key]
            if type(value) not in (float, int) or not isfinite(value) or value <= 0:
                raise ValueError(f"invalid {key}")
        for bound in ("min", "max"):
            if type(facts["polygon_sides"][bound]) is not int:
                raise ValueError(f"invalid polygon_sides.{bound}")
    except (ValueError, KeyError, TypeError) as exc:
        raise RuntimeError(f"Invalid Napkin shared facts: {exc}") from exc


_validate(FACTS)


def shared_fact(*keys):
    """Resolve a data path also usable in a statically extracted CONTRACT."""
    value = FACTS
    for key in keys:
        value = value[key]
    return value

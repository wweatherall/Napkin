"""Load the required facts shared with the viewport, with no FreeCAD dependency.

Entry points: read_shared_facts, shared_fact."""
from functools import cache
import json
from math import isfinite
from pathlib import Path

FILENAME = "shared_facts.json"
FACTS_PATH = Path(__file__).resolve().parents[1] / FILENAME


@cache
def read_shared_facts(path=FACTS_PATH):
    """Keep the bytes for worker identity alongside the values parsed from them."""
    try:
        raw = path.read_bytes()
        facts = json.loads(raw)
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
        tolerance = facts["geometry_tolerance_mm"]
        if type(tolerance) not in (float, int) or not isfinite(tolerance) or tolerance <= 0:
            raise ValueError("invalid geometry_tolerance_mm")
        for bound in ("min", "max"):
            if type(facts["polygon_sides"][bound]) is not int:
                raise ValueError(f"invalid polygon_sides.{bound}")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise RuntimeError(f"Cannot read Napkin shared facts at {path}: {exc}") from exc
    return raw, facts


def shared_fact(*keys, facts=None):
    """Resolve a data path also usable in a statically extracted CONTRACT."""
    value = read_shared_facts()[1] if facts is None else facts
    for key in keys:
        value = value[key]
    return value

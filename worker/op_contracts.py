"""Collect and validate the per-op CONTRACT dictionaries declared by the worker handlers (H189–H194)."""
import ast
import marshal
import math
import os
import re
import sys
from importlib import import_module
from pathlib import Path
from shared_facts import shared_fact
from quantity import KINDS, describe, parse_tag

WORKER_DIR = Path(__file__).resolve().parent

_CONTRACTS = None
_REFERS_TO_PATHS = None
_SCAN_CACHE = None
# Plain text pre-filter before ast.parse: strictly looser than the AST check (matches inside strings, comments and
# indented blocks too) so any top-level `class ...Actions` passes, regardless of bases, aliases, decorators or line splits.
_ACTIONS_HINT_RE = re.compile(r"^\ufeff?[ \t\f]*class(?:[ \t\f]|\\\n)+\w*Actions\b", re.M)
MIN_DIRECTION_LENGTH = 1e-9
# The viewport sends plane/face normals rounded to 0.001 per component.
# Rounding a unit vector can change its length by up to sqrt(3) * 0.0005.
UNIT_DIRECTION_TOLERANCE = 1e-3
IN_PLANE_TOLERANCE = 1e-6


def _get_contracts():
    global _CONTRACTS
    if _CONTRACTS is None:
        _CONTRACTS = collect_contracts()
    return _CONTRACTS


def _is_number(val):
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def _is_integer(val):
    if isinstance(val, bool):
        return False
    if isinstance(val, int):
        return True
    return isinstance(val, float) and math.isfinite(val) and val.is_integer()


def _check_basic_kind(val, kind):
    if kind == "any":
        return True, ""
    if kind in ("int-convertible", "float-convertible"):
        label = "convertible to an integer" if kind == "int-convertible" else "convertible to a finite number"
        if not (_is_number(val) or isinstance(val, str)):
            return False, label
        convert = int if kind == "int-convertible" else float
        try:
            converted = convert(val)
        except (ValueError, OverflowError):
            return False, label
        return kind == "int-convertible" or math.isfinite(converted), label
    if kind == "finite number":
        limit = sys.float_info.max
        return _is_number(val) and -limit <= val <= limit, "a finite number"
    if kind == "number":
        return _is_number(val), "a number"
    if kind == "integer":
        return _is_integer(val), "an integer"
    if kind == "bool":
        return isinstance(val, bool), "a bool"
    if kind == "string":
        return isinstance(val, str), "a string"
    if kind == "[string]":
        return isinstance(val, list) and all(isinstance(x, str) for x in val), "a list of strings"
    if kind == "[number, number]":
        return (
            isinstance(val, list) and len(val) == 2 and all(_is_number(x) for x in val),
            "a list of two numbers",
        )
    if kind == "[number, number, number]":
        return (
            isinstance(val, list) and len(val) == 3 and all(_is_number(x) for x in val),
            "a list of three numbers",
        )
    if kind == "[[number, number, number]]":
        return (
            isinstance(val, list)
            and all(isinstance(pt, list) and len(pt) == 3 and all(_is_number(x) for x in pt) for pt in val),
            "a list of 3-number lists",
        )
    if kind == "[op]":
        return (
            isinstance(val, list) and bool(val)
            and all(isinstance(o, dict) and isinstance(o.get("id"), str) and isinstance(o.get("type"), str) for o in val),
            "a non-empty list of ops, each with an id and a type",
        )
    return isinstance(val, dict), "an object"


def _check_object(val, path, required, optional=None):
    if not isinstance(val, dict):
        return f"{path} must be an object"
    fields = {**required, **(optional or {})}
    for key in val:
        if key not in fields:
            return f"{path} has unknown field {key}"
    for key in required:
        if key not in val:
            return f"{path}.{key} is required"
    for key, kind in fields.items():
        if key in val:
            problem = _check_kind(val[key], kind, f"{path}.{key}")
            if problem:
                return problem
    return None


def _check_vector(val, kind, path):
    limit = sys.float_info.max
    if (not isinstance(val, (list, tuple)) or len(val) != 3
            or not all(_is_number(x) and -limit <= x <= limit for x in val)):
        return f"{path} must be a list of three finite numbers"
    if kind in ("Point", "Displacement"):
        return None
    length = math.hypot(*val)
    if length <= MIN_DIRECTION_LENGTH:
        return f"{path} must be a nonzero direction"
    if kind == "UnitDirection" and not 1 - UNIT_DIRECTION_TOLERANCE <= length <= 1 + UNIT_DIRECTION_TOLERANCE:
        return f"{path} must have length 1"
    return None


def _check_kind(val, kind, path):
    if kind in ("Point", "Displacement", "Direction", "UnitDirection"):
        return _check_vector(val, kind, path)
    if kind == "Rotation":
        return _check_object(val, path, {"axis": "UnitDirection", "angle": "finite number", "center": "Point"})
    if kind == "FacePlane":
        return _check_object(val, path, {"normal": "Direction", "point": "Point"})
    if kind == "TieFace":  # a pull's or cut's end on a named board's face (T334, I40)
        return _check_object(val, path, {"normal": "Direction", "point": "Point"},
                             {"body": "string", "factor": "finite number"})   # factor: ÷2 is 0.5 (T345)
    if kind == "TieSwitches":   # H699, I125: the preferences' "ties" switches an action was made under
        return _check_object(val, path, {}, {k: "bool" for k in (
            "between_faces", "corner", "drawn_on_face", "trim_follows_cutter", "copies_tie", "move_unties",
            "property_edit_unties", "move_snap_ties")})
    if kind == "TapeEnd":   # one end of a tape measurement: where it was, and the board it was on (if any)
        return _check_object(val, path, {"point": "Point"}, {"body": "string"})
    if kind == "TapeMeasure":   # a value tied to a tape-measure reading between two ends (tape links, links.py)
        return _check_object(val, path, {"a": "TapeEnd", "b": "TapeEnd"},
                             {"along": "Direction", "along_body": "string", "factor": "finite number"})
    if kind == "FitSpec":
        if not isinstance(val, dict):
            return f"{path} must be an object"
        if "fit_mode" in val:
            problem = _check_kind(val["fit_mode"], "integer", f"{path}.fit_mode")
            if problem:
                return problem
            if val["fit_mode"] not in (0, 1, 2):
                return f"{path}.fit_mode must be one of 0, 1, 2"
        return None
    if kind == "CutRef":
        return _check_object(val, path, {"body": "nonempty string", "op": "nonempty string"})
    if kind == "PropertySnapshot":
        return _check_object(val, path, {"value": "string", "expression": "string"})
    if kind == "AssemblyCopyIds":
        if not isinstance(val, dict):
            return f"{path} must map assembly ids to destination ids"
        for source, dest in val.items():
            if not isinstance(source, str) or not (
                isinstance(dest, str) or _check_basic_kind(dest, "[string]")[0]
            ):
                return f"{path} must map assembly ids to a string or list of strings"
        return None
    if kind == "BoardSteps":   # T347: a Group history click, {BodyId: step} for each shape in the group
        if not isinstance(val, dict) or not val or not all(
                isinstance(bid, str) and bid and _check_basic_kind(step, "integer")[0] for bid, step in val.items()):
            return f"{path} must map board ids to whole step numbers"
        return None
    if kind == "nonempty string":
        return None if isinstance(val, str) and val else f"{path} must be a nonempty string"
    if kind == "FaceRef":
        return _check_object(val, path, {"body": "nonempty string", "normal": "UnitDirection", "point": "Point"},
                             {"touch": "Point"})   # H806: a run of drawings on one curved face's tangent plane
    if kind == "Plane":
        # Free planes have always accepted an axis of any length. Saved ops use this for oblique planes.
        fields = {"on": "FaceRef"} if isinstance(val, dict) and "on" in val else {"normal": "Direction", "origin": "Point"}
        return _check_object(val, path, fields, {"xdir": "Direction"})
    if kind == "Target":
        problem = _check_object(val, path, {}, {"rect": "nonempty string", "face": "FaceRef", "region": "Region"})
        if problem:
            return problem
        if not val:
            return f"{path} must specify rect, face or region"
        if "rect" in val and "face" in val:
            return f"{path} cannot combine rect and face"
        return None
    if kind == "Region":
        return _check_object(val, path, {"outline": "[Point]", "normal": "UnitDirection"},
                             {"holes": "[[Point]]", "lines": "[string]"})
    if kind == "EdgeRef":
        return _check_object(val, path, {"body": "nonempty string", "a": "Point", "b": "Point"})
    if kind in ("[Point]", "[[Point]]", "[EdgeRef]"):
        if not isinstance(val, list):
            return f"{path} must be a list"
        for index, item in enumerate(val):
            problem = _check_kind(item, kind[1:-1], f"{path}[{index}]")
            if problem:
                return problem
        return None
    ok, label = _check_basic_kind(val, kind)
    return None if ok else f"{path} must be {label}"


# ---------- units (units probe, docs/probes/2026-12-17-units-probe.md) ----------
# Every numeric field names its kind of value with "unit" (quantity.KINDS). `unit_when` picks another kind from a
# sibling field, e.g. a chamfer's size2 is an angle when its kind is "angle". Geometry kinds carry theirs: a Point,
# Displacement, FaceRef point, Plane origin or EdgeRef is in mm, a Rotation's angle in degrees, a Direction a number.
# For now only a field's own value, or the items of its list, may be tagged: points inside a Plane, FaceRef, EdgeRef,
# Region or Target stay bare (a tag there is refused as bad geometry). Op fields of kind [op] are untagged op by op.
NUMERIC_KINDS = ("number", "finite number", "integer", "int-convertible", "float-convertible",
                 "[number, number]", "[number, number, number]", "[[number, number, number]]")


def field_unit(op, spec):
    """The kind of value a field holds in this op, or None for a field that holds no measured number."""
    unit = spec.get("unit") or ("length" if spec.get("kind") in ("Point", "Displacement") else None)
    for sibling, choices in spec.get("unit_when", {}).items():
        chosen = dict.get(op, sibling) if isinstance(op, dict) else None
        if isinstance(chosen, str):     # a malformed sibling (a list) is validate's to refuse, not a crash here
            unit = choices.get(chosen, unit)
    return unit


def _untag(val, unit):
    """(the bare value, a problem or None). A tagged value {"q": x, "unit": kind} must be the field's kind; lists
    are untagged item by item. Bare numbers pass as they are: they are read as the field's declared kind."""
    if isinstance(val, list):
        out = []
        for item in val:
            bare, problem = _untag(item, unit)
            if problem:
                return val, problem
            out.append(bare)
        return out, None
    try:
        q = parse_tag(val)
    except (ValueError, TypeError, OverflowError) as exc:
        return val, str(exc)
    if q is None:
        return val, None
    if unit is None:
        return val, "isn't a measured value, so it takes no unit"
    if q.dim != KINDS[unit]:
        return val, f"is {q.describe()}, and it needs {describe(unit)}"
    return q.value, None


def untag(op, contracts=None):
    """`op` with every tagged value that matches its field's kind replaced by the bare number, so the journal, the
    sync prefix and the handlers only ever see bare numbers (saved files never change). A tag of the wrong kind is
    left in place for `validate` to refuse with the unit problem."""
    if not isinstance(op, dict) or not isinstance(dict.get(op, "type"), str):
        return op       # not an op this can read: validate refuses it, op by op, as before the probe
    contract = (contracts if contracts is not None else _get_contracts()).get(dict.get(op, "type"))
    if contract is None:
        return op
    out = op
    for fname, spec in contract.get("fields", {}).items():
        if not dict.__contains__(op, fname):
            continue
        val = dict.__getitem__(op, fname)
        if spec.get("kind") == "[op]" and isinstance(val, list):
            bare = [untag(sub, contracts) for sub in val]      # a board step's ops are journalled with it
            if any(b is not s for b, s in zip(bare, val)):
                if out is op:
                    out = dict(op)
                out[fname] = bare
            continue
        unit = field_unit(op, spec)
        if unit is None or not parse_tag_any(val):      # no tag: nothing to copy (the usual case, kept cheap)
            continue
        bare, problem = _untag(val, unit)
        if problem is None:
            if out is op:
                out = dict(op)
            out[fname] = bare
    return out


def unit_problem(op, contracts=None):
    """The first unit problem among op's tagged values (wrong kind, bad tag, a tag where no unit goes), or None.
    Only units: the rest of the contract is validate's."""
    if not isinstance(op, dict) or not isinstance(dict.get(op, "type"), str):
        return None
    contracts = contracts if contracts is not None else _get_contracts()
    contract = contracts.get(dict.get(op, "type"))
    if contract is None:
        return None
    for fname, spec in contract.get("fields", {}).items():
        if not dict.__contains__(op, fname):
            continue
        val = dict.__getitem__(op, fname)
        if spec.get("kind") == "[op]" and isinstance(val, list):
            for sub in val:
                problem = unit_problem(sub, contracts)
                if problem:
                    return problem
            continue
        unit = field_unit(op, spec)
        if unit is None:
            if parse_tag_any(val):
                return f"{op['type']}: {fname} isn't a measured value here, so it takes no unit"
            continue
        problem = _untag(val, unit)[1]
        if problem:
            return f"{op['type']}: {fname} {problem}"
    return None


def parse_tag_any(val):
    """True when a value is, or holds (in a list or a dict, at any depth), a tagged quantity."""
    if isinstance(val, list):
        return any(parse_tag_any(v) for v in val)
    if isinstance(val, dict):
        return set(val) == {"q", "unit"} or any(parse_tag_any(v) for v in val.values())
    return False


def _normalized(vector):
    scale = max(map(abs, vector))
    scaled = [component / scale for component in vector]
    length = math.hypot(*scaled)
    return [component / length for component in scaled]


def _check_rect_x(x, plane):
    normal = plane["on"]["normal"] if "on" in plane else plane["normal"]
    tolerance = IN_PLANE_TOLERANCE
    if sum(c != 0 for c in normal) > 1 and all(abs(round(c, 3) - c) < 1e-12 for c in normal):
        # The first edge is sent unrounded, so its dot with a rounded oblique normal need not vanish.
        tolerance = UNIT_DIRECTION_TOLERANCE
    dot = sum(a * b for a, b in zip(_normalized(x), _normalized(normal)))
    return "x must lie in the plane" if abs(dot) >= tolerance else None


def validate(op, contracts=None):
    """Return the first contract problem string for op, or None if valid or uncontracted."""
    if not isinstance(op, dict):
        return None
    if contracts is None:
        contracts = _get_contracts()
    op_type = dict.get(op, "type")
    contract = contracts.get(op_type)
    if contract is None:
        return None
    fields = contract.get("fields", {})
    if op_type == "property_edit":
        # Historical fit edits get the mode diagnostic before any missing-field error.
        mode = dict.get(op, "mode")
        if mode not in fields["mode"]["choices"]:
            return f"unknown property_edit mode {mode!r}"
    for fname, spec in fields.items():
        required_without = spec.get("required_without")
        required = spec.get("required", True) or (required_without and not dict.get(op, required_without))
        if required and not dict.__contains__(op, fname):
            return f"{op_type}: missing {fname}"
    if dict.__contains__(op, "history_apply"):
        origin = dict.get(op, "history_apply")
        if not (isinstance(origin, dict) and set(origin) == {"from", "batch"}
                and all(isinstance(v, str) and v for v in origin.values())):
            return f"{op_type}: invalid branch source"
    for fname in dict.keys(op):
        if fname not in ("id", "type", "history_apply") and fname not in fields:
            return f"{op_type}: unknown field {fname}"
    for fname, spec in fields.items():
        if not dict.__contains__(op, fname):
            continue
        val = dict.__getitem__(op, fname)
        if val is None and spec.get("nullable"):
            continue
        unit = field_unit(op, spec)
        if unit is not None:
            val, problem = _untag(val, unit)
            if problem:
                return f"{op_type}: {fname} {problem}"
        elif spec.get("kind") == "[op]" and isinstance(val, list):
            # A board step's ops run later, inside its handler: their tags are checked now, with the outer op.
            for sub in val:
                problem = unit_problem(sub, contracts)
                if problem:
                    return f"{op_type}: {fname}: {problem}"
        elif parse_tag_any(val):
            # A field that declares no unit (a text, a profile, a Properties value whose kind only its row knows)
            # takes no tag: refused, so a tag never slips into the handler or the journal unchecked.
            return f"{op_type}: {fname} isn't a measured value here, so it takes no unit"
        kind = "Direction" if op_type == "rect" and fname == "x" else spec["kind"]
        problem = _check_kind(val, kind, fname)
        if problem:
            return f"{op_type}: {problem}"
        if "min" in spec and val < spec["min"]:
            return f"{op_type}: {fname} must be at least {spec['min']}"
        if "max" in spec and val > spec["max"]:
            return f"{op_type}: {fname} must be at most {spec['max']}"
        if "choices" in spec and val not in spec["choices"]:
            return f"{op_type}: {fname} must be one of {', '.join(map(str, spec['choices']))}"
        if "min_abs" in spec and abs(float(val)) < spec["min_abs"]:
            return f"{op_type}: {fname} is zero"
    if op_type == "move" and dict.get(op, "cut") and not any(_untag(dict.__getitem__(op, "vector"), "length")[0]):
        return "move: distance is zero"
    if op_type == "rect" and dict.__contains__(op, "x"):
        problem = _check_rect_x(_untag(dict.__getitem__(op, "x"), "number")[0], dict.__getitem__(op, "plane"))
        if problem:
            return f"{op_type}: {problem}"
    return None


def coerce_integers(op, contracts=None):
    """Return op, untagged (`untag`), with whole-number floats for integer-kind contract fields converted to int."""
    if not isinstance(op, dict):
        return op
    if contracts is None:
        contracts = _get_contracts()
    op = untag(op, contracts)
    contract = contracts.get(dict.get(op, "type"))
    if contract is None:
        return op
    out = op
    for fname, spec in contract.get("fields", {}).items():
        if not dict.__contains__(op, fname):
            continue
        val = dict.__getitem__(op, fname)
        kind = spec["kind"]
        if kind == "integer" and isinstance(val, float) and math.isfinite(val) and val.is_integer():
            if out is op:
                out = dict(op)
            out[fname] = int(val)
        elif kind == "FitSpec" and isinstance(val, dict) and "fit_mode" in val:
            mode = val["fit_mode"]
            if isinstance(mode, float) and math.isfinite(mode) and mode.is_integer():
                if out is op:
                    out = dict(op)
                fit_copy = dict(val)
                fit_copy["fit_mode"] = int(mode)
                out[fname] = fit_copy
        elif kind == "BoardSteps" and isinstance(val, dict) and any(
                isinstance(step, float) and math.isfinite(step) and step.is_integer() for step in val.values()):
            if out is op:
                out = dict(op)
            out[fname] = {bid: int(step) if isinstance(step, float) and math.isfinite(step) and step.is_integer()
                          else step for bid, step in val.items()}
    return out


def _actions_classes(tree):
    return [
        node.name
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name.endswith("Actions")
    ]


def _might_hold_actions(name, text):
    """Plain text check before ast.parse; strictly looser than the parse so no action class or model.py contract is missed."""
    if name == "model.py":
        return "CONTRACT" in text
    return bool(_ACTIONS_HINT_RE.search(text))


def _is_default_dir(worker_dir):
    return worker_dir is WORKER_DIR or Path(worker_dir).resolve() == WORKER_DIR


class _ResolveSharedFacts(ast.NodeTransformer):
    """Inline only shared_fact() calls with literal paths, without importing handlers."""

    def visit_Call(self, node):
        if isinstance(node.func, ast.Name) and node.func.id == "shared_fact" and not node.keywords:
            keys = [ast.literal_eval(arg) for arg in node.args]
            return ast.Constant(shared_fact(*keys))
        return node


def _extract_contracts(tree):
    found = []
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in ("CONTRACT", "CONTRACTS"):
                    val = ast.literal_eval(_ResolveSharedFacts().visit(node.value))
                    found.extend(val if isinstance(val, list) else [val])
    return found


def ready_made():
    """What reading every module's source works out here and in model.action_mixins(), kept in a file by the page's build
    (web/lean/pack_freecad.cjs): reading them took a page 1.5 s and 14 MB at each start. None anywhere else."""
    path = os.environ.get("NAPKIN_READY_MADE")
    if not path:
        return None
    with open(path, "rb") as f:
        return marshal.load(f)


def _scan_worker(worker_dir=WORKER_DIR, *, parse_all=False):
    """One pass over worker_dir: return (contracts, mixins) where contracts is {op_type: contract} and mixins is
    [(module_name, class_name), ...] in sorted filename, then source order."""
    worker_dir = Path(worker_dir)
    if not worker_dir.is_dir():
        return {}, []
    contracts = {}
    mixins = []
    for name in sorted(os.listdir(worker_dir)):
        if not name.endswith(".py") or name.startswith("test_"):
            continue
        path = worker_dir / name
        text = path.read_text(encoding="utf-8")
        if not parse_all and not _might_hold_actions(name, text):
            continue
        tree = ast.parse(text, str(path))
        classes = _actions_classes(tree)
        if name != "model.py":
            module = name[:-3]
            mixins.extend((module, cls_name) for cls_name in classes)
        if not (classes or name == "model.py"):
            continue
        for contract in _extract_contracts(tree):
            op_type = contract.get("type")
            if not op_type:
                raise ValueError(f"{name}: CONTRACT missing 'type'")
            if op_type in contracts:
                raise ValueError(f"{name}: duplicate CONTRACT for op type '{op_type}'")
            contracts[op_type] = contract
    return contracts, mixins


def discover_worker(worker_dir=WORKER_DIR):
    """Discover both contracts and *Actions mixins in one pass over worker_dir.
    For the real worker folder, reuses ready_made() (web build) or this process's single scan."""
    if _is_default_dir(worker_dir):
        if (ready := ready_made()):
            return dict(ready["contracts"]), [tuple(m) for m in ready["mixins"]]
        global _SCAN_CACHE
        if _SCAN_CACHE is None:
            _SCAN_CACHE = _scan_worker(WORKER_DIR)
        contracts, mixins = _SCAN_CACHE
        return dict(contracts), list(mixins)
    return _scan_worker(worker_dir)


def collect_contracts(worker_dir=WORKER_DIR):
    """Discover every *Actions module (and model.py) in worker_dir and return {op_type: contract}."""
    return discover_worker(worker_dir)[0]


def discover_mixins(worker_dir=WORKER_DIR):
    """Return [(module_name, class_name), ...] for every top-level *Actions class in worker_dir."""
    return discover_worker(worker_dir)[1]


def contract_paths(worker_dir=WORKER_DIR):
    """Return {op_type: {"creates": [...], "refers_to": [...]}} for hello."""
    contracts = _get_contracts() if _is_default_dir(worker_dir) else collect_contracts(worker_dir)
    return {
        op_type: {
            "creates": list(contract.get("creates", [])),
            "refers_to": list(contract.get("refers_to", [])),
        }
        for op_type, contract in contracts.items()
    }


def _get_refers_to_paths():
    global _REFERS_TO_PATHS
    if _REFERS_TO_PATHS is None:
        _REFERS_TO_PATHS = {
            op_type: tuple(tuple(p.split(".")) for p in contract.get("refers_to", ()))
            for op_type, contract in _get_contracts().items()
        }
    return _REFERS_TO_PATHS


def _walk_path(cur, parts, idx=0):
    if idx >= len(parts):
        return cur
    if isinstance(cur, (list, tuple)):
        out = []
        for item in cur:
            val = _walk_path(item, parts, idx)
            if isinstance(val, (list, tuple)):
                out.extend(val)
            elif val is not None:
                out.append(val)
        return out
    if not isinstance(cur, dict):
        return None
    part = parts[idx]
    if part.endswith("[]"):
        part = part[:-2]
    if part == "*":
        out = []
        for value in cur.values():
            val = _walk_path(value, parts, idx + 1)
            if isinstance(val, (list, tuple)):
                out.extend(val)
            elif val is not None:
                out.append(val)
        return out
    if part not in cur:
        return None
    return _walk_path(cur[part], parts, idx + 1)


def op_refs(op, contracts=None):
    """Non-empty ID strings that `op` refers to, read from its contract's `refers_to`."""
    if not isinstance(op, dict):
        return []
    op_type = op.get("type")
    if not isinstance(op_type, str):
        return []
    if contracts is None:
        paths = _get_refers_to_paths().get(op_type, ())
    else:
        contract = contracts.get(op_type)
        paths = tuple(tuple(p.split(".")) for p in contract.get("refers_to", ())) if contract is not None else ()
    out = []
    for parts in paths:
        val = _walk_path(op, parts)
        if isinstance(val, (list, tuple)):
            for item in val:
                if isinstance(item, str) and item:
                    out.append(item)
        elif isinstance(val, str) and val:
            out.append(val)
    return out


def result_checks(op_type):
    """Resolve the declared test checks only when a scenario needs them."""
    for reference in _get_contracts().get(op_type, {}).get("ensures", ()):
        module, name = reference.rsplit(".", 1)
        yield name.removeprefix("check_").replace("_", " "), getattr(import_module(module), name)

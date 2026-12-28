"""Names, construction history, and edit levels from the live FreeCAD model and its journal."""
from collections import defaultdict
import re

import FreeCAD as App

from board_kinds import is_array_assembly, is_assembly, is_board, is_definition, is_row, linear_row_of, row_answers, row_host, single_board_tip
from common import OpError, _mm, board_label
from feature_stack import BAKED, KEPT_LAST, active_pattern, board_shape_chain, kept_last_stack, shape_chain

CONTRACT = {
    "type": "rename",
    "fields": {
        "kind": {"kind": "string", "choices": ["board", "drawing", "component", "assembly", "row"]},
        "object_id": {"kind": "nonempty string"},
        "label": {"kind": "string"},
    },
    "refers_to": ["object_id"],
    "creates": ["id"],
    "tool": "viewport/property_panel.gd",
}

POLYGONS = {
    3: ("Triangle", "triangular"), 4: ("Quadrilateral", "quadrilateral"),
    5: ("Pentagon", "pentagonal"), 6: ("Hexagon", "hexagonal"),
    7: ("Heptagon", "heptagonal"), 8: ("Octagon", "octagonal"),
    9: ("Nonagon", "nonagonal"), 10: ("Decagon", "decagonal"),
    11: ("Hendecagon", "hendecagonal"), 12: ("Dodecagon", "dodecagonal"),
}
PROFILES = {"rect": ("Rectangle", "rectangular"), "circle": ("Circle", "circular"),
            "line": ("Line", "linear"), "arc": ("Arc", "curved"), "oval": ("Oval", "oval"), "curve": ("Curve", "curved")}
STEPS = {"resize_stock": "Pull", "fit": "Fit", "unfit": "Unfit", "untie": "Untie", "mirror": "Mirror",
         "make_assembly": "Group", "make_component": "Make Component", "make_unique": "Make Unique",
         "detach": "Detach", "set_material": "Paint", "turn_grain": "Turn Grain"}
MADE_UP = re.compile(r"\bBoard \d+\b")     # FreeCAD's label for a board nobody named (common.board_label)
# These groups organize the native feature tree but are not edit levels.
COLLECTIONS = {"Boards", "ComponentDefinitions", "Rectangles", "Lines", "MirrorSources", "DeletedObjects"}


def _profile(op, obj=None):
    kind = op.get("type")
    if not kind and obj is not None:
        if obj.TypeId == "Part::Plane" or getattr(obj, "SSRole", "") == "rect-profile":
            kind = "rect"
        elif getattr(obj, "SSRole", "") == "polygon-profile":
            kind = "polygon"
        elif getattr(obj, "Geometry", []):
            kind = {"Part::GeomEllipse": "oval", "Part::GeomLineSegment": "line", "Part::GeomArcOfCircle": "arc", "Part::GeomBSplineCurve": "curve",
                    "Part::GeomCircle": "circle"}.get(obj.Geometry[0].TypeId)
    if kind == "polygon":
        sides = int(op["sides"]) if "sides" in op else len(obj.Geometry) - 1
        return POLYGONS.get(sides, (f"{sides}-sided polygon", f"{sides}-sided"))
    return PROFILES.get(kind, ("Drawing", ""))


def set_label(obj, label):
    """Keep the entered text even when another object already uses the same label."""
    preferences = App.ParamGet("User parameter:BaseApp/Preferences/Document")
    if preferences.GetBool("DuplicateLabels", False):
        obj.Label = label
        return
    had_preference = "DuplicateLabels" in preferences.GetBools()
    preferences.SetBool("DuplicateLabels", True)
    try:
        obj.Label = label
    finally:
        if had_preference:
            preferences.SetBool("DuplicateLabels", False)
        else:
            preferences.RemBool("DuplicateLabels")


def rolled_back(body):
    """The shape steps after a Body's Tip ([] when Tip is the last step, or not in the chain)."""
    chain = board_shape_chain(body)
    tip = single_board_tip(body)
    names = [f.Name for f in chain]
    return chain[names.index(tip.Name) + 1:] if tip is not None and tip.Name in names else []


def _and(names):
    """'A', 'A and B', 'A, B and C'."""
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _counted(names):
    """'Leg', 'Leg and Rail', '2 Legs' (a name given twice is counted, not repeated), 'Rail and 2 Legs'."""
    unique = list(dict.fromkeys(names))
    return _and([name if names.count(name) == 1 else f"{names.count(name)} {name}s" for name in unique])


def missing_drawing_names(ids, ops=()):
    """Human names for drawings that are no longer in the document, using Napkin's own naming (given label if
    renamed, else the profile kind from the op that made it, else 'Drawing'), counted with `_counted`."""
    by_id = {}
    renamed = {}
    for op in ops:
        oid = op.get("id")
        if oid:
            by_id[oid] = op
        if op.get("type") == "rename" and op.get("kind") == "drawing" and op.get("object_id"):
            label = op.get("label", "").strip()
            if label:
                renamed[op["object_id"]] = label
    return _counted([renamed.get(lid) or _profile(by_id.get(lid, {}))[0] for lid in ids])


def _length(q):
    return float(getattr(q, "Value", q))


def _own_label(feat):
    """A step's Label without the number FreeCAD puts after one another object already has ("Fillet 6.35 mm005")."""
    return re.sub(r"(?<=[^\W\d])\d{3,}$", "", feat.Label)


def step_name(feat, size=True):
    """A step as a message names it: Properties' words and its size, in mm (`session.lengths_in` puts it in the window's
    units), never FreeCAD's Label. Anything that isn't a step answers its Label."""
    body = feat.getParentGeoFeatureGroup() if feat.TypeId == "PartDesign::Pad" else None
    first = board_shape_chain(body)[:1] if body is not None else []
    step = step_of(feat, 0 if first and first[0].Name == feat.Name else 1)
    detail = step["detail"].format(*(f"{_mm(mm)} mm" for mm in step["detail_mm"]))
    return f"{step['label']} ({detail})" if size and detail else step["label"]


def step_of(feat, index):
    """One shape step as Properties lists it (T312 section 3): William's words, never FreeCAD's type names.
    `detail` is a template whose `{0}` are lengths in `detail_mm`, formatted by the window in the model's units."""
    t = feat.TypeId
    prof = getattr(feat, "Profile", None)
    base = prof[0] if prof else None
    kind = _profile({}, base)[0] if base is not None else "Drawing"
    detail, mm = "", []
    if getattr(feat, "SSChamferToPoint", False):
        label = "Chamfer to a point"
    elif getattr(feat, "SSStopped", False):
        label = f"Stopped {feat.SSStopKind}"
        detail, mm = "length {0}", [_length(feat.Length)]
    elif t == "PartDesign::Pad":
        mm = [_length(feat.Length)]
        if index == 0:
            label = f"{'Shape' if kind == 'Drawing' else kind} & Pull"
            detail = "{0} thick"
        else:
            label = "Pull" if kind == "Drawing" else f"{kind} pull"
            detail = "+{0}"
    elif t == "PartDesign::Pocket":
        label = "Cut" if kind == "Drawing" else f"{kind} cut"
        if getattr(feat, "SSThrough", False) or str(getattr(feat, "Type", "")) == "ThroughAll":
            detail = "through"
        else:
            detail, mm = "depth {0}", [_length(feat.Length)]
    elif t == "PartDesign::Fillet":
        label, detail, mm = "Round edges", "radius {0}", [_length(feat.Radius)]
    elif t == "PartDesign::Chamfer":
        label, detail, mm = "Chamfer edges", "{0}", [_length(feat.Size)]
    elif t == "PartDesign::Hole":       # H414: the preset by name (Screw hole #8), else the diameter
        label = "Screw hole"
        preset = feat.Label[len("Screw hole "):] if feat.Label.startswith("Screw hole ") else ""
        detail, mm = (preset, []) if preset else ("{0}", [_length(feat.Diameter)])
    elif feat.Name.startswith("ProfilePipe"):
        label = "Edge profile"
        detail = _own_label(feat).partition(" ")[2]
    elif t in ("PartDesign::AdditivePipe", "PartDesign::SubtractivePipe"):
        label = "Sweep"
    elif "Loft" in t:
        label = "Loft"
    elif t == "PartDesign::AdditiveEllipsoid":
        label = "Egg"
    elif t == "PartDesign::FeatureBase" and getattr(feat.BaseFeature, "TypeId", "") == "Part::Scale":
        step = feat.BaseFeature                         # what it was made as, and FreeCAD's Scale (scale_base.py)
        first = getattr(step.Base, "Tip", None) if step.Base is not None else None
        label = f"{step_of(first, 0)['label']} & Scale" if first is not None else "Scale"
        each = [step.UniformScale] * 3 if step.Uniform else [step.XScale, step.YScale, step.ZScale]
        detail = " × ".join(f"{f:.4g}" for f in ([each[0]] if step.Uniform else each)) + " times"
    elif t in ("PartDesign::Revolution", "PartDesign::Groove"):
        label = _own_label(feat)
        if _length(feat.Angle) < 360 - 1e-6:
            detail = f"{_length(feat.Angle):g}°"
    else:
        label = _own_label(feat)
    return dict(feature=feat.Name, label=label, detail=detail, detail_mm=mm)


def bake_stacks(body):
    """The stacks Bake in (T415) can take a step from, as `(row, pre, stack)`: the one ending at Tip, and on an
    array's host the one under its pattern (`row`, else None), whose copies carry it."""
    tip = body.Tip
    row = linear_row_of(body)
    out = []
    if tip is not None and tip is not row:
        out.append((None,) + kept_last_stack(tip))
    if active_pattern(body) is not None and row.BaseFeature is not None:
        out.append((row,) + kept_last_stack(row.BaseFeature))
    return [entry for entry in out if entry[2]]


def bake_of(feat, bakeable=None):
    """A step's Bake in (T415): `bake`, the op Properties' right-click sends (`op_bake`'s `of`), for a dress-up or
    screw hole kept last that Bake in can take (`bakeable`, names from `bake_stacks`); `baked` once it is one of the
    board's ordinary steps."""
    if feat.TypeId not in KEPT_LAST:
        return {}
    if getattr(feat, "Label2", "") == BAKED:
        return dict(baked=True)
    if bakeable is not None and feat.Name not in bakeable:
        return {}
    of = (getattr(feat, "SSOps", "") or getattr(feat, "SSOp", "")).split(",")[0]
    return dict(bake=of) if of else {}


def _made_by(feat):
    """The IDs of the ops that made a step ([]: FreeCAD did)."""
    return [i for i in (getattr(feat, "SSOps", "") or getattr(feat, "SSOp", "")).split(",") if i]


def _row_label(row):
    return f"{row.SSOp} array"


class NamingActions:
    def op_rename(self, op):
        kind, target = op["kind"], op["object_id"]
        if kind in ("board", "component"):
            obj = self.body(target)
            if kind == "component":
                obj = self.definition(obj)
        elif kind == "assembly":
            obj = self.assemblies().get(target)
        elif kind == "row":
            obj = next((r for r in self.doc.Objects if is_row(r)
                        and getattr(r, "SSSource", "") == target), None)
        else:
            obj = self.drawing(target)
        if obj is None:
            raise OpError(f"'{target}' no longer exists", about=[target])
        label = op["label"].strip()
        if obj.Label == label:
            # FreeCAD omits a transaction for a same-value Label assignment. Keep
            # one native undo per accepted op without rewriting label expressions.
            target_obj = self.board(obj).label_target
            secondary = target_obj.Label2
            target_obj.Label2 = secondary + " "
            target_obj.Label2 = secondary
        else:
            set_label(obj, label)
        if kind == "component" and is_definition(obj):
            obj.ComponentName = label
        return [bid for bid, body in self.bodies().items()
                if body == obj or (kind == "component" and self.definition(body) == obj)]


class ModelNames:
    """One index per snapshot. Native parent links determine containment, journal entries explain construction."""
    def __init__(self, model, applied=()):
        self.model = model
        self.bodies = model.bodies()
        self.assemblies = model.assemblies()
        self.drawings = {}
        self.rows = defaultdict(list)
        for obj in model.doc.Objects:
            if line := getattr(obj, "SSLineId", ""):
                self.drawings[line] = obj
            elif profile := getattr(obj, "RectId", ""):
                self.drawings.setdefault(profile, obj)
            if is_row(obj) and (source := getattr(obj, "SSSource", "")):
                self.rows[source].append(obj)
        self._is_ok = [entry["status"] == "ok" for entry in applied]
        self.entries = [entry for entry, ok in zip(applied, self._is_ok) if ok]
        self.ops = {entry["op"]["id"]: entry["op"] for entry in self.entries}
        self.order = {oid: pos for pos, oid in enumerate(self.ops)}
        self.renamed = {(op["kind"], op["object_id"]): op["label"].strip()
                        for op in self.ops.values() if op["type"] == "rename"}
        self._geometry, self._shapes = {}, {}
        self._path_cache = {}
        self._paths = None
        self._made_by = None
        # Reverse indices maintained by path() / assembly_name() / row_name() for incremental update().
        self._parent_of = {}
        self._children = defaultdict(set)
        self._mirror_deps = defaultdict(set)
        self._row_deps = defaultdict(set)
        self._def_users = defaultdict(set)
        self._id_of = {}
        for bid, obj in self.bodies.items():
            self._id_of[obj.Name] = bid
            dfn = self.model.definition(obj)
            if dfn is not None:
                self._def_users[dfn.Name].add(obj.Name)
        for rid, obj in self.drawings.items():
            self._id_of[obj.Name] = rid

    def _history_sources(self):
        effects, copies, assembly_origins = defaultdict(list), {}, {}
        for entry in self.entries:
            op = entry["op"]
            oid, kind = op["id"], op["type"]
            if kind == "make_assembly":
                assembly_origins[op["new_id"]] = (op["new_id"], oid)
            if kind == "move" and op.get("copy"):
                count = int(op.get("count", 1))
                destinations = iter(op.get("new_ids", []))
                for source in op.get("targets", []):
                    for index in range(1, count + 1):
                        copies[next(destinations, f"{source}_{index + 1}")] = (source, oid)
                for source, groups in op.get("groups", {}).items():
                    for dest in groups if isinstance(groups, list) else [groups]:
                        assembly_origins[dest] = (source, oid)
            elif kind == "mirror" and not op.get("replace"):
                destinations = iter(op.get("new_ids", []))
                for source in op["targets"]:
                    copies[next(destinations, f"{source}_m")] = (source, oid)
            for bid in entry.get("changed") or ():
                effects[bid].append(oid)
        return effects, copies, assembly_origins

    def _profile_ids(self, op):
        target = op.get("target", {})
        if rid := target.get("rect"):
            return [rid]
        return target.get("region", {}).get("lines", [])

    def _extrusions(self, definition):
        found = {o.SSOp: o for o in getattr(definition, "Group", [])
                 if o.TypeId in ("Part::Extrusion", "PartDesign::Pad", "PartDesign::Pocket") and getattr(o, "SSOp", "")
                 and not getattr(o, "SSChamferToPoint", False)
                 and not getattr(o, "SSStopped", False)}
        return sorted(found.items(), key=lambda pair: self.order.get(pair[0], -1))

    def _drawn_as(self, ext):
        """(shape, adjective) of the drawing an extrusion pushes, and the op that drew it."""
        profile_ids = self._profile_ids(self.ops.get(ext.SSOp, {}))
        profile = self.ops.get(profile_ids[0], {}) if len(profile_ids) == 1 else {}
        base = ext.Profile[0] if getattr(ext, "Profile", None) else getattr(ext, "Base", None)
        return _profile(profile, base), profile_ids

    def shape_word(self, definition):
        """What a part is called for its shape (H905, William 2026-12-27): the shape it was first made as, so a later
        cut, hole or flat doesn't change it. A drawing with no everyday name for its solid (a rectangle, lines and
        arcs) makes a "Board"."""
        if definition.Name in self._shapes:
            return self._shapes[definition.Name]
        word = "Board"
        extrusions = self._extrusions(definition)
        for oid, ext in extrusions:
            op = self.ops.get(oid, {})
            if not op or op["type"] == "new_board":
                shape, adjective = self._drawn_as(ext)[0]
                if shape == "Circle":
                    word = "Cylinder"
                elif shape == "Oval" or (shape, adjective) in POLYGONS.values() or shape.endswith("-sided polygon"):
                    word = adjective.capitalize() + " prism"
                else:
                    continue
                break
        if not extrusions:
            spun = next((o for o in getattr(definition, "Group", []) if o.TypeId == "PartDesign::Revolution"), None)
            if spun is not None:
                word = "Sphere" if getattr(spun, "SSRevolveKind", "") == "sphere" else "Turning"
        self._shapes[definition.Name] = word
        return word

    def _board_steps_named(self, obj):
        definition = self.model.definition(obj)
        if definition.Name in self._geometry:
            return self._geometry[definition.Name]
        steps = {}
        for oid, ext in self._extrusions(definition):
            op = self.ops.get(oid, {})
            for rid in self._drawn_as(ext)[1]:
                steps[rid] = _profile(self.ops.get(rid, {}), self.drawings.get(rid))[0]
            if not op or op["type"] == "new_board":
                if op:
                    steps[oid] = "Pull"
            else:
                steps[oid] = "Cut" if op["distance"] < 0 else "Pull"
        # Every other shape step (rounded or chamfered edges, an edge profile, a loft, a sweep) by Properties' name
        # for it (H415, G05).
        # (A row's pattern is in the chain too; the row's breadcrumb says Array for it.)
        for i, feat in enumerate(shape_chain(definition)):
            oid = getattr(feat, "SSOp", "")
            label = step_of(feat, i)["label"] if oid and oid not in steps else ""
            if label in ("Round edges", "Chamfer edges", "Chamfer to a point", "Stopped chamfer", "Stopped fillet", "Edge profile", "Loft", "Sweep") or label.endswith(" & Scale"):
                steps[oid] = label
        self._geometry[definition.Name] = steps
        return steps

    def _given(self, obj, address, *defaults):
        label = obj.Label
        if label and (label not in defaults and not MADE_UP.fullmatch(label) or self.renamed.get(address) == label):
            return label
        return ""

    def board_name(self, obj):
        """The one name a part has, everywhere (H905): what a person typed, else its shape and its number."""
        if given := self.given_name(obj):
            return given
        word, number = self.shape_word(self.model.definition(obj)), board_label(obj.BodyId)
        return f"{word} {number[6:]}" if number.startswith("Board ") else word

    def given_name(self, obj):
        """The name a person gave this board, or the board it is a copy of; "" for neither."""
        bid = obj.BodyId
        if label := self._given(obj, ("board", bid), board_label(bid), bid):
            return label
        definition = self.model.definition(obj)
        source = getattr(definition, "BodyId", "")
        if definition != obj and (label := self._given(definition, ("component", bid), source, board_label(source))):
            return label
        return ""

    def spoken(self, text):
        """Words on their way to a person, with each board's made-up "Board 5" said as its name. A message is written
        with FreeCAD's labels, which stay as they are in the file."""
        if not MADE_UP.search(text):
            return text
        boards = {board_label(bid): obj for bid, obj in self.bodies.items()}
        typed = {self.given_name(obj) for obj in self.bodies.values()}

        def say(match):
            label = match[0]
            obj = boards.get(label)
            return label if obj is None or label in typed else self.board_name(obj)

        return MADE_UP.sub(say, text)

    def spoken_in(self, data):
        """`spoken` for every piece of text in a reply."""
        if isinstance(data, str):
            return self.spoken(data)
        if isinstance(data, dict):
            return {key: self.spoken_in(value) for key, value in data.items()}
        if isinstance(data, list):
            return [self.spoken_in(value) for value in data]
        return data

    def piece_name(self, piece):
        """What a board joined into another is called (H898). Make unique copies the hidden pieces and FreeCAD relabels
        the copies ("Board 001"), so a copy is called what the first of its kind is."""
        first = min((o for o in self.model.doc.findObjects(Type="PartDesign::Body")
                     if getattr(o, "BodyId", "") == piece.BodyId and getattr(o, "SSRole", "") == "deleted"),
                    key=lambda o: o.ID, default=piece)
        return self.board_name(first)

    def drawing_name(self, identity, obj):
        return self._given(obj, ("drawing", identity), identity) or _profile(self.ops.get(identity, {}), obj)[0]

    def assembly_name(self, obj):
        aid = getattr(obj, "AssemblyId", "")
        # A mirror group's own label names its boards by ID (mirror.py, T347), and keeps it when Make unique or Delete
        # leaves no mirrored pair (H880): it is never shown, the boards it still mirrors are named as the panel does.
        made = obj.Label.removeprefix("Mirrored ").split(", ") if obj.Label.startswith("Mirrored ") else []
        if not all(bid in self.bodies or board_label(bid) != bid for bid in made):
            made = []
        if given := self._given(obj, ("assembly", aid), aid, *([obj.Label] if made else [])):
            return given
        here = [bid for bid in made if bid in self.bodies] if getattr(obj, "SSKind", "") == "mirror" else []
        for bid in here:
            self._mirror_deps[bid].add(obj.Name)
        return "Mirrored " + _counted([self.board_name(self.bodies[bid]) for bid in here]) if here else "Assembly"

    def _row_member(self, row):
        source = self.bodies.get(getattr(row, "SSSource", ""))
        group = self.model.assembly_of(source) if source is not None else None
        if not is_array_assembly(group):
            return source
        while group.outer is not None:
            group = group.outer
        return group

    def row_name(self, row):
        if not hasattr(row, "SSOp"):
            return row.Label
        answers = row_answers(row)
        named_after = {"host": row_host(row), "base": getattr(row, "Base", None), None: None}[answers.named_after]
        source = self.bodies.get(getattr(row, "SSSource", ""))
        if source is not None:
            self._row_deps[source.BodyId].add(row.Name)
        if named_after is not None and is_board(named_after):
            self._row_deps[named_after.BodyId].add(row.Name)
        defaults = [_row_label(row)]
        if answers.label_suffix:
            for obj in (named_after, source):
                if label := getattr(obj, "Label", ""):
                    defaults.append(f"{label} {answers.label_suffix}")
        if label := self._given(row, ("row", row.SSSource), *defaults):
            return label
        member = self._row_member(row)
        name = "Board" if member is None else (
            self.assembly_name(member) if is_assembly(member) else self.board_name(member))
        return f"{name} × {self.model.row_total_count(row)}"

    def row_for(self, source):
        rows = self.rows.get(source)
        return rows[0] if rows else None

    def _native_parent(self, obj):
        parents = [parent for parent in obj.InList
                   if parent.Name not in COLLECTIONS and obj in getattr(parent, "Group", ())]
        # A Part can also list members of its subgroups. Prefer the innermost group.
        return next((p for p in parents if not any(other in p.Group for other in parents)), None)

    def _slot_row(self, obj):
        slot = getattr(obj, "SSArray", "")
        return self.model.doc.getObject(slot) if slot else None

    def _row_of(self, obj):
        return self.row_for(getattr(obj, "BodyId", "")) or self._slot_row(obj)

    def _parent(self, obj):
        native = self._native_parent(obj)
        if is_row(obj) and hasattr(obj, "SSSource"):
            member = self._row_member(obj)
            if member is not None:
                if (previous_row := self._slot_row(member)) is not None and previous_row != obj:
                    return previous_row
                # a row's boards aren't in FreeCAD's group themselves: the row is (H878)
                return self._native_parent(member) or self.model.assembly_of(row_host(obj))
        if is_array_assembly(obj) or getattr(obj, "_part", None) is not None:
            # a repeated group: the row, that copy, its inner groups, the board
            group = obj.outer if is_array_assembly(obj) else self.model.assembly_of(obj)
            while is_array_assembly(group) and group.one_board:
                group = group.outer
            return group if is_array_assembly(group) else obj.arr
        if is_board(obj) and (row := self._row_of(obj)) is not None:
            return row
        if getattr(obj, "SSLineId", "") or getattr(obj, "RectId", ""):
            owner = self.bodies.get(getattr(obj, "OnBody", ""))
            if owner is not None:
                return owner
            if is_definition(native):
                return self.bodies.get(getattr(native, "BodyId", ""))
        return native

    def _level(self, obj):
        if is_board(obj):
            return dict(kind="component", id=obj.BodyId, label=self.board_name(obj))
        if is_assembly(obj):
            level = dict(kind="assembly", id=obj.AssemblyId, label=self.assembly_name(obj))
            return dict(level, mirror=True) if getattr(obj, "SSKind", "") == "mirror" else level
        if is_row(obj):
            return dict(kind="row", id=getattr(obj, "SSSource", obj.Name), label=self.row_name(obj))
        if rid := getattr(obj, "SSLineId", "") or getattr(obj, "RectId", ""):
            return dict(kind="drawing", id=rid, label=self.drawing_name(rid, obj))
        kind = "component" if obj.TypeId in ("App::Part", "PartDesign::Body", "App::Link") else "group"
        return dict(kind=kind, id=obj.Name, label=obj.Label)

    def path(self, obj):
        chain = []
        seen = set()
        path = [dict(kind="model", id="", label="Model")]
        while obj is not None and obj.Name not in seen:
            if obj.Name in self._path_cache:
                path = self._path_cache[obj.Name]
                break
            seen.add(obj.Name)
            parent = self._parent(obj)
            chain.append((obj, parent))
            obj = parent
        for member, parent in reversed(chain):
            path = [*path, self._level(member)]
            self._path_cache[member.Name] = path
            pname = parent.Name if parent is not None else ""
            old_p = self._parent_of.get(member.Name)
            if old_p is not None and old_p != pname:
                self._children[old_p].discard(member.Name)
            self._parent_of[member.Name] = pname
            if pname:
                self._children[pname].add(member.Name)
        return path

    def paths(self):
        if self._paths is None:
            self._paths = {identity: self.path(obj) for identity, obj in (self.bodies | self.drawings).items()}
        return self._paths

    def _unlink(self, name):
        old_p = self._parent_of.pop(name, None)
        if old_p:
            self._children[old_p].discard(name)

    def _sync_entries(self, applied, k):
        """Roll entries/ops/order/renamed back to prefix k of applied and append applied[k:] in O(suffix)."""
        ok_at_k = sum(self._is_ok[:k])
        removed = self.entries[ok_at_k:]
        removed_renames = set()
        if removed:
            for e in removed:
                oid = e["op"]["id"]
                self.ops.pop(oid, None)
                self.order.pop(oid, None)
                if e["op"]["type"] == "rename":
                    removed_renames.add((e["op"]["kind"], e["op"]["object_id"]))
            del self.entries[ok_at_k:]
        self._is_ok = self._is_ok[:k]
        for entry in applied[k:]:
            ok = entry["status"] == "ok"
            self._is_ok.append(ok)
            if ok:
                op = entry["op"]
                oid = op["id"]
                self.order[oid] = len(self.entries)
                self.ops[oid] = op
                self.entries.append(entry)
                if op["type"] == "rename":
                    key = (op["kind"], op["object_id"])
                    self.renamed[key] = op["label"].strip()
                    removed_renames.discard(key)
        if removed_renames:
            for key in removed_renames:
                self.renamed.pop(key, None)
            for e in self.entries:
                op = e["op"]
                if op["type"] == "rename":
                    key = (op["kind"], op["object_id"])
                    if key in removed_renames:
                        self.renamed[key] = op["label"].strip()
        self._made_by = None

    def _drop_obj(self, obj):
        try:
            name = obj.Name
        except ReferenceError:
            return
        self._id_of.pop(name, None)
        self._path_cache.pop(name, None)
        self._unlink(name)

    def update_paths(self, applied, k, old_entries, new_entries, touched_ids):
        """Incrementally update cached paths for the boards/drawings/parents touched by applied[k:] (H738).
        Returns self._paths, or None if a full rebuild is needed (e.g. an unindexed rect couldn't be found)."""
        self._sync_entries(applied, k)
        if self._paths is None:
            return self.paths()
        paths = dict(self._paths)
        removed_rects = {e["op"]["id"] for e in old_entries if e["op"]["type"] == "rect"}
        added_rects = [e["op"]["id"] for e in new_entries if e["status"] == "ok" and e["op"]["type"] == "rect"]
        removed_rects -= set(added_rects)

        # Remove undone/dropped rect drawings
        invalidated = set()
        for rid in removed_rects:
            obj = self.drawings.pop(rid, None)
            paths.pop(rid, None)
            if obj is not None:
                self._drop_obj(obj)

        # Locate newly added rect drawings without scanning all doc.Objects (they are created at the end).
        new_drawings = []
        if added_rects:
            want = set(added_rects)
            for obj in reversed(self.model.doc.Objects):
                if not want:
                    break
                rid = getattr(obj, "RectId", "")
                if rid in want and not getattr(obj, "SSLineId", ""):
                    self.drawings[rid] = obj
                    self._id_of[obj.Name] = rid
                    new_drawings.append((rid, obj))
                    want.discard(rid)
            if want:
                return None

        # A push_pull on a rect can replace/re-label its drawing object (e.g. Plane -> Push sketch).
        pp_rects = set()
        for e in (*old_entries, *new_entries):
            if e["op"]["type"] == "push_pull":
                pp_rects.update(self._profile_ids(e["op"]))
        pp_rects -= removed_rects
        for rid in pp_rects:
            old_obj = self.drawings.get(rid)
            cur_obj = self.model.rect_obj(rid)
            if old_obj is not None and old_obj is not cur_obj:
                self._drop_obj(old_obj)
            if cur_obj is not None:
                self.drawings[rid] = cur_obj
                self._id_of[cur_obj.Name] = rid
                invalidated.add(cur_obj.Name)
            else:
                self.drawings.pop(rid, None)
                paths.pop(rid, None)

        # Collect directly affected object names and clear their geometry caches.
        stack = []
        seen_names = set()

        def mark(name):
            if name and name not in seen_names:
                seen_names.add(name)
                stack.append(name)

        def mark_deps(ident):
            for asm_name in self._mirror_deps.get(ident, ()):
                mark(asm_name)
            for row_name in self._row_deps.get(ident, ()):
                mark(row_name)

        for ident in touched_ids:
            obj = self.bodies.get(ident)
            if obj is not None:
                if obj.TypeId == "Napkin::ArrayMember":
                    fresh = self.model.bodies().get(ident)
                    if fresh is not None:
                        self.bodies[ident] = obj = fresh
                dfn = self.model.definition(obj)
                if dfn is not None:
                    self._geometry.pop(dfn.Name, None)
                    self._shapes.pop(dfn.Name, None)
                    for user_name in self._def_users.get(dfn.Name, ()):
                        mark(user_name)
                        user_id = self._id_of.get(user_name)
                        if user_id:
                            mark_deps(user_id)
                mark(obj.Name)
            asm = self.assemblies.get(ident)
            if asm is not None:
                mark(asm.Name)
            drw = self.drawings.get(ident)
            if drw is not None:
                mark(drw.Name)
            for r in self.rows.get(ident, ()):
                mark(r.Name)
            mark_deps(ident)

        # Propagate invalidation down to every child whose cached path passes through a marked object.
        while stack:
            name = stack.pop()
            invalidated.add(name)
            for child in self._children.get(name, ()):
                mark(child)

        for name in invalidated:
            self._path_cache.pop(name, None)
            self._unlink(name)

        for name in invalidated:
            ident = self._id_of.get(name)
            if ident is not None:
                obj = self.bodies.get(ident) or self.drawings.get(ident)
                if obj is not None:
                    paths[ident] = self.path(obj)

        for rid, obj in new_drawings:
            paths[rid] = self.path(obj)

        self._paths = paths
        return paths

    def _history(self, bids, *, row=None, assembly=None):
        effects, copies, assembly_origins = self._history_sources()
        steps = {}
        for bid in bids:
            if bid not in self.bodies:
                continue
            steps.update(self._board_steps_named(self.bodies[bid]))
            lineage = set()
            before = len(self.order)
            while bid not in lineage:
                lineage.add(bid)
                for oid in effects[bid]:
                    if self.order[oid] >= before: continue
                    op = self.ops[oid]
                    if op["type"] in STEPS:
                        steps[oid] = STEPS[op["type"]]
                    elif op["type"] == "move" and not op.get("copy"):
                        steps[oid] = "Move"
                if bid not in copies:
                    break
                bid, oid = copies[bid]
                before = self.order[oid]
                op = self.ops[oid]
                steps[oid] = "Mirror" if op["type"] == "mirror" else (
                    "Array" if int(op.get("count", 1)) > 1 or op.get("divide") else "Copy")
        while assembly in assembly_origins:
            source, oid = assembly_origins[assembly]
            steps[oid] = "Group" if source == assembly else "Array"
            if source == assembly:
                break
            assembly = source
        if row is not None and getattr(row, "SSOp", "") in self.ops:
            steps[row.SSOp] = "Array"
        return [steps[oid] for oid in sorted(steps, key=lambda oid: self.order.get(oid, -1))]

    def board_details(self, body):
        obj = self.bodies[body]
        return dict(label=self.board_name(obj), history=self._history([body]), path=self.path(obj),
                    rename=dict(kind="board", object_id=body), **self.board_steps(obj))

    def board_steps(self, obj):
        """A board's 3D shape steps (T312): each with whether it is in the board's shape now (`active`, up to Tip),
        whether it is Tip, and whether FreeCAD could build it (`valid`, else `error`). `step` is Tip's place (1-based)
        and followers report the steps of their shared definition."""
        ref = self.model.board(obj)
        if not ref.shown.steps_back:
            return dict(steps=[], step=0)
        definition = ref.definition
        chain = board_shape_chain(definition)
        tip = single_board_tip(definition)
        names = [f.Name for f in chain]
        at = names.index(tip.Name) + 1 if tip is not None and tip.Name in names else len(chain)
        from edit_drawing import sketch_of
        steps = []
        native_row = linear_row_of(definition) is not None
        bakeable = {f.Name for _, _, stack in bake_stacks(definition) for f in stack}
        for i, feat in enumerate(chain):
            step = step_of(feat, i)
            valid = feat.isValid() and not feat.Shape.isNull()
            step.update(active=i < at, tip=i + 1 == at, valid=valid, ops=[] if native_row else self.step_ops(feat),
                        body=obj.BodyId, first=i == 0, made_by=_made_by(feat),
                        error="" if valid else (feat.getStatusString() or "FreeCAD couldn't build this step"),
                        **bake_of(feat, bakeable))
            if sketch_of(feat) is not None and getattr(feat, "SSRevolveKind", "") != "sphere":
                step["drawn"] = True            # "Edit outline" on its menu (H864)
            steps.append(step)
        return dict(steps=steps, step=at)

    def group_steps(self, members, selected=""):
        """A group's history (T347), by the board's own formula: the shape steps of every shape the group holds, in
        the order they were made. One shape (a component, a pair mirrored from one board, a row of boards) gives
        exactly that board's steps. Several (William's mirrored pair of two boards) interleave in the order FreeCAD
        made their features (`ID`); a step remade earlier on its board (Apply just this step) stays in its board's order.
        Each step's `at` is where a click on it leaves every shape: `{BodyId: step}`, each shape at its last step
        made by then (never before its first, which is the board itself); `set_board_tip` takes it as `members`.
        Steps whose `at` match (one board's steps made before another board was) leave the group alike: the window
        takes a click on one to the last of them, which is the one shown.
        A step of one of several shapes names its board (`board`) and has no Apply just this step (`ops` empty)."""
        shapes, seen = [], set()
        # The selected board stands for its shape when it can step its shape itself (a linked copy can), so a group of
        # one shape reached through a copy keeps that board's history and its Apply just this step.
        members = sorted(members, key=lambda obj: obj.BodyId != selected)
        for obj in members:
            ref = self.model.board(obj)
            if not ref.shown.steps_back or ref.definition.Name in seen:
                continue
            seen.add(ref.definition.Name)
            shapes.append((obj, ref.definition))
        if not shapes:
            return dict(steps=[], step=0, mixed=False)
        if len(shapes) == 1:
            obj, _ = shapes[0]
            found = self.board_steps(obj)
            for i, step in enumerate(found["steps"]):
                step["at"] = {obj.BodyId: i + 1}
                if obj.BodyId != selected:
                    step["ops"] = []    # Apply just this step goes to the selected board, which only copies this one
            return dict(found, mixed=False)
        merged = []                     # (when made, shape, place on its own board, feature)
        for s, (obj, definition) in enumerate(shapes):
            when = -1
            for i, feat in enumerate(board_shape_chain(definition)):
                when = max(when, feat.ID)   # FreeCAD numbers objects as made; a board's own steps keep their order
                merged.append((when, s, i, feat))
        merged.sort(key=lambda m: (m[0], m[1], m[2]))
        tips = []
        for obj, definition in shapes:
            chain = board_shape_chain(definition)
            tip = single_board_tip(definition)
            names = [f.Name for f in chain]
            tips.append(names.index(tip.Name) + 1 if tip is not None and tip.Name in names else len(chain))
        steps, counts = [], [0] * len(shapes)
        names = [self.board_name(obj) for obj, _ in shapes]
        for k, (_, s, i, feat) in enumerate(merged):
            obj = shapes[s][0]
            counts[s] = i + 1
            step = step_of(feat, i)
            valid = feat.isValid() and not feat.Shape.isNull()
            step.update(active=i < tips[s], tip=i + 1 == tips[s], valid=valid, ops=[], body=obj.BodyId, first=i == 0,
                        made_by=_made_by(feat), board=names[s] if names.count(names[s]) == 1
                        else f"{names[s]} ({board_label(obj.BodyId)})",
                        at={o.BodyId: max(c, 1) for (o, _), c in zip(shapes, counts)},
                        error="" if valid else (feat.getStatusString() or "FreeCAD couldn't build this step"))
            steps.append(step)
        # The shown step is the last whose `at` every shape has reached: where they all are after a group click (the
        # steps before a later board's first leave the group just as that first does, so they show it), and, when a
        # board was stepped back on its own, the last step before it, so a click on any later step brings it forward.
        now = {obj.BodyId: tip for (obj, _), tip in zip(shapes, tips)}
        shown = max((k + 1 for k, step in enumerate(steps) if all(now[b] >= at for b, at in step["at"].items())),
                    default=1)
        # `mixed`: the boards are where no single step leaves them (one was stepped back on its own), so a click on the
        # step shown still moves them.
        return dict(steps=steps, step=shown, mixed=steps[shown - 1]["at"] != now)

    def step_ops(self, feat):
        """The ops that made one shape step, in the op list's order: the ops it records (`SSOps`, a hole run's
        several) and the drawings they push. Apply just this step (H446) sends these back. A step made by Apply just
        this step records its fresh IDs (`<op id>.<n>`): those are found inside that op. [] for one the op list
        doesn't hold (a step made in FreeCAD)."""
        if self._made_by is None:
            from board_steps import fresh_ops
            self._made_by = {o["id"]: (o, self.order[oid]) for oid, op in self.ops.items()
                             if op["type"] == "board_apply_step" for o in fresh_ops(op)}
        find = lambda i: (self.ops[i], self.order[i]) if i in self.ops else self._made_by.get(i)
        made = [found for i in (getattr(feat, "SSOps", "") or getattr(feat, "SSOp", "")).split(",")
                if i and (found := find(i))]
        drawn = [found for op, _ in made for p in self._profile_ids(op) if (found := find(p))]
        ops = {op["id"]: (op, at) for op, at in drawn + made}
        return [op for op, at in sorted(ops.values(), key=lambda x: x[1])]

    def drawing_details(self, body, obj):
        label = self.drawing_name(body, obj)
        history = [_profile(self.ops[body], obj)[0]] if body in self.ops else []
        return dict(label=label, history=history, path=self.path(obj), rename=dict(kind="drawing", object_id=body))

    def group_details(self, body, group):
        source, kind = group["source"], group["kind"]
        if kind == "row":
            row = self.row_for(source)
            if row is None:
                raise OpError(f"'{source}' no longer belongs to an array", about=[source])
            member = self._row_member(row)
            members = ([m.BodyId for m in self.model.assembly_members(member)]
                       if is_assembly(member) else [row.SSSource])
            return dict(label=self.row_name(row), history=self._history(members, row=row), path=self.path(row),
                        rename=dict(kind=kind, object_id=row.SSSource))
        if kind == "assembly":
            obj = self.assemblies[source]
            return dict(label=self.assembly_name(obj), history=self._history(group["members"], assembly=source),
                        path=self.path(obj), rename=dict(kind=kind, object_id=source))
        obj = self.bodies[body]
        definition = self.model.definition(obj)
        origin = getattr(definition, "BodyId", "")
        label = self._given(definition, ("component", body), origin, board_label(origin)) or self.board_name(obj)
        return dict(label=label, history=self._history([body]), path=self.path(obj),
                    rename=dict(kind=kind, object_id=body))

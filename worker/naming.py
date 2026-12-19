"""Names, construction history, and edit levels from the live FreeCAD model and its journal."""
from collections import defaultdict

import FreeCAD as App

from board_kinds import is_assembly, is_board, is_definition, is_row, linear_row_of, row_answers, row_host, single_board_tip
from common import OpError, board_label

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
            "line": ("Line", "linear"), "arc": ("Arc", "curved"), "curve": ("Curve", "curved")}
STEPS = {"resize_stock": "Pull", "fit": "Fit", "unfit": "Unfit", "mirror": "Mirror",
         "make_assembly": "Group", "make_component": "Make Component", "make_unique": "Make Unique",
         "detach": "Detach", "set_material": "Paint", "turn_grain": "Turn Grain"}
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
            kind = {"Part::GeomLineSegment": "line", "Part::GeomArcOfCircle": "arc", "Part::GeomBSplineCurve": "curve",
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


def shape_chain(body):
    """A Body's 3D shape steps in order (T312): its PartDesign features joined by BaseFeature, from the base Pad to
    the last feature, whether or not Tip is there. A fit's retained stock Pad sits beside the chain, not in it.
    Features past Tip keep their place in `Group` and their own Shape (probes/H405-board-history.py)."""
    feats = [o for o in getattr(body, "Group", ()) if o.isDerivedFrom("PartDesign::Feature")]
    names = {f.Name for f in feats}
    bases = {f.BaseFeature.Name for f in feats if getattr(f, "BaseFeature", None) is not None}
    best = []
    for end in feats:
        if end.Name in bases:
            continue
        chain, f = [], end
        while f is not None and f.Name in names and f not in chain:
            chain.append(f)
            f = getattr(f, "BaseFeature", None)
        if len(chain) >= len(best):
            best = chain
    return best[::-1]


def board_shape_chain(body):
    """The definition's steps. A native row repeats its input and keeps any whole-row edits downstream."""
    pattern = linear_row_of(body)
    if pattern is None:
        return shape_chain(body)
    feature = getattr(pattern, "SSHistoryEnd", None) or pattern.BaseFeature
    chain = []
    while feature is not None and feature.isDerivedFrom("PartDesign::Feature") and feature not in chain:
        chain.append(feature)
        feature = feature.BaseFeature
    return chain[::-1]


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


def _length(q):
    return float(getattr(q, "Value", q))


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
        detail = feat.Label.split(" ", 1)[1] if " " in feat.Label else ""
    elif t in ("PartDesign::AdditivePipe", "PartDesign::SubtractivePipe"):
        label = "Sweep"
    elif "Loft" in t:
        label = "Loft"
    else:
        label = feat.Label
    return dict(feature=feat.Name, label=label, detail=detail, detail_mm=mm)


BAKED = "Baked in"      # a baked feature's Label2 (FreeCAD's Description): undone with the op, readable in FreeCAD
KEPT_LAST = ("PartDesign::Fillet", "PartDesign::Chamfer", "PartDesign::SubtractivePipe", "PartDesign::AdditivePipe",
             "PartDesign::Hole")      # fillet.py LAST_TYPES (T415); naming can't import fillet


def kept_last_stack(tip, *, stop_at=None, types=KEPT_LAST):
    """`(pre, stack)`: the consecutive dress-ups and screw holes kept last (T415) ending at `tip`, bottom to top, and
    the step under them (`fillet.trailing_dressups`). A baked one is an ordinary step: the walk stops there."""
    cur, stack, seen = tip, [], set()
    while cur is not None and cur is not stop_at and cur.Name not in seen and cur.TypeId in types \
            and getattr(cur, "Label2", "") != BAKED:
        seen.add(cur.Name)
        stack.append(cur)
        if cur.TypeId in ("PartDesign::Fillet", "PartDesign::Chamfer"):
            base = getattr(cur, "Base", None)
            prev = base[0] if base and base[0] is not None else getattr(cur, "BaseFeature", None)
        else:
            prev = getattr(cur, "BaseFeature", None)
            if prev is None and cur.TypeId != "PartDesign::Hole":
                spine = getattr(cur, "Spine", None)
                prev = spine[0] if spine and spine[0] is not None else None
        cur = prev
    stack.reverse()
    return cur, stack


def bake_stacks(body):
    """The stacks Bake in (T415) can take a step from, as `(row, pre, stack)`: the one ending at Tip, and on an
    array's host the one under its pattern (`row`, else None), whose copies carry it."""
    tip = body.Tip
    row = linear_row_of(body)
    out = []
    if tip is not None and tip is not row:
        out.append((None,) + kept_last_stack(tip))
    if row is not None and row.BaseFeature is not None:
        chain = shape_chain(body)
        if tip is not None and row in chain and tip in chain and chain.index(row) <= chain.index(tip):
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
        self.entries = [entry for entry in applied if entry["status"] == "ok"]
        self.ops = {entry["op"]["id"]: entry["op"] for entry in self.entries}
        self.order = {oid: pos for pos, oid in enumerate(self.ops)}
        self.renamed = {(op["kind"], op["object_id"]): op["label"].strip()
                        for op in self.ops.values() if op["type"] == "rename"}
        self._geometry = {}
        self._path_cache = {}
        self._made_by = None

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

    def _board_geometry(self, obj):
        definition = self.model.definition(obj)
        if definition.Name in self._geometry:
            return self._geometry[definition.Name]
        extrusions = {o.SSOp: o for o in getattr(definition, "Group", [])
                      if o.TypeId in ("Part::Extrusion", "PartDesign::Pad", "PartDesign::Pocket") and getattr(o, "SSOp", "")
                      and not getattr(o, "SSChamferToPoint", False)}
        steps, features = {}, []
        base_name = "Board"
        for oid, ext in sorted(extrusions.items(), key=lambda pair: self.order.get(pair[0], -1)):
            op = self.ops.get(oid, {})
            profile_ids = self._profile_ids(op)
            if profile_ids:
                for rid in profile_ids:
                    steps[rid] = _profile(self.ops.get(rid, {}), self.drawings.get(rid))[0]
            profile = self.ops.get(profile_ids[0], {}) if len(profile_ids) == 1 else {}
            base_obj = ext.Profile[0] if getattr(ext, "Profile", None) else getattr(ext, "Base", None)
            shape, adjective = _profile(profile, base_obj)
            if not op or op["type"] == "new_board":
                if base_name == "Board" and adjective:
                    base_name = {"Rectangle": "Rectangular board", "Circle": "Cylinder"}.get(shape,
                                                                                             adjective.capitalize() + " prism")
                if op:
                    steps[oid] = "Pull"
            else:
                cutting = op["distance"] < 0
                steps[oid] = "Cut" if cutting else "Pull"
                noun = ("hole" if op.get("through") else "recess") if cutting else "addition"
                phrase = " ".join(filter(None, (adjective, noun)))
                article = "an" if phrase[0].lower() in "aeiou" else "a"
                features.append(f"{article} {phrase}")
        # Every other shape step (rounded or chamfered edges, an edge profile, a loft, a sweep) by Properties' name
        # for it (H415, G05).
        # (A row's pattern is in the chain too; the row's breadcrumb says Array for it.)
        for i, feat in enumerate(shape_chain(definition)):
            oid = getattr(feat, "SSOp", "")
            label = step_of(feat, i)["label"] if oid and oid not in steps else ""
            if label in ("Round edges", "Chamfer edges", "Chamfer to a point", "Edge profile", "Loft", "Sweep"):
                steps[oid] = label
        description = base_name
        if features:
            description += " with " + " and ".join(features)
        self._geometry[definition.Name] = (description, steps)
        return description, steps

    def _given(self, obj, address, *defaults):
        label = obj.Label
        if label and (label not in defaults or self.renamed.get(address) == label):
            return label
        return ""

    def board_name(self, obj):
        bid = obj.BodyId
        if label := self._given(obj, ("board", bid), board_label(bid), bid):
            return label
        definition = self.model.definition(obj)
        source = getattr(definition, "BodyId", "")
        if definition != obj and (label := self._given(definition, ("component", bid), source, board_label(source))):
            return label
        return self._board_geometry(obj)[0]

    def drawing_name(self, identity, obj):
        return self._given(obj, ("drawing", identity), identity) or _profile(self.ops.get(identity, {}), obj)[0]

    def assembly_name(self, obj):
        aid = getattr(obj, "AssemblyId", "")
        made = obj.Label.removeprefix("Mirrored ").split(", ") if obj.Label.startswith("Mirrored ") else []
        if made and getattr(obj, "SSKind", "") == "mirror" and all(bid in self.bodies for bid in made):
            # A mirror group's own label names its boards by ID (mirror.py, T347): name them as the panel does.
            return self._given(obj, ("assembly", aid), aid, obj.Label) or "Mirrored " + _counted(
                [self.board_name(self.bodies[bid]) for bid in made])
        return self._given(obj, ("assembly", aid), aid) or "Assembly"

    def _row_member(self, row):
        source = self.bodies.get(getattr(row, "SSSource", ""))
        assembly = self.model.assembly_of(source) if source is not None else None
        if assembly is not None and getattr(assembly, "SSParentArray", "") == row.Name:
            return assembly
        return source

    def row_name(self, row):
        if not hasattr(row, "SSOp"):
            return row.Label
        answers = row_answers(row)
        named_after = {"host": row_host(row), "base": getattr(row, "Base", None), None: None}[answers.named_after]
        source = self.bodies.get(getattr(row, "SSSource", ""))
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
        return f"Array of {self.model.row_total_count(row)} {name}"

    def row_for(self, source):
        rows = self.rows.get(source)
        return self._master_row(rows[0]) if rows else None

    def _master_row(self, row):
        source = self.bodies.get(row.SSSource)
        assembly = self.model.assembly_of(source) if source is not None else None
        master = getattr(assembly, "SSParentArray", "")
        master = self.model.doc.getObject(master) if master else None
        return master if master is not None and master.SSOp == row.SSOp else row

    def _native_parent(self, obj):
        parents = [parent for parent in obj.InList
                   if parent.Name not in COLLECTIONS and obj in getattr(parent, "Group", ())]
        # A Part can also list members of its subgroups. Prefer the innermost group.
        return next((p for p in parents if not any(other in p.Group for other in parents)), None)

    def _slot_row(self, obj):
        slot = getattr(obj, "SSArray", "")
        row = self.model.doc.getObject(slot) if slot else None
        return self._master_row(row) if row is not None else None

    def _row_of(self, obj):
        return self.row_for(getattr(obj, "BodyId", "")) or self._slot_row(obj)

    def _parent(self, obj):
        native = self._native_parent(obj)
        if is_row(obj) and hasattr(obj, "SSSource"):
            member = self._row_member(obj)
            if member is not None:
                if (previous_row := self._slot_row(member)) is not None and previous_row != obj:
                    return previous_row
                return self._native_parent(member)
        if is_assembly(obj):
            if master := getattr(obj, "SSParentArray", ""):
                return self.model.doc.getObject(master)
            anchor = self.bodies.get(getattr(obj, "SSAnchor", ""))
            row = self._row_of(anchor) if anchor is not None else None
            if row is not None and is_assembly(self._row_member(row)):
                return row
        if is_board(obj):
            row = self._row_of(obj)
            if native is not None and is_assembly(native):
                if (master := getattr(native, "SSParentArray", "")) and (row is None or row.Name == master):
                    return native
                anchor = self.bodies.get(getattr(native, "SSAnchor", ""))
                anchor_row = self._row_of(anchor) if anchor is not None else None
                if (anchor_row is not None and row == anchor_row
                        and is_assembly(self._row_member(anchor_row))):
                    return native
            if row is not None:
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
            return dict(kind="assembly", id=obj.AssemblyId, label=self.assembly_name(obj))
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
            chain.append(obj)
            obj = self._parent(obj)
        for member in reversed(chain):
            path = [*path, self._level(member)]
            self._path_cache[member.Name] = path
        return path

    def paths(self):
        return {identity: self.path(obj) for identity, obj in (self.bodies | self.drawings).items()}

    def _history(self, bids, *, row=None, assembly=None):
        effects, copies, assembly_origins = self._history_sources()
        steps = {}
        for bid in bids:
            if bid not in self.bodies:
                continue
            steps.update(self._board_geometry(self.bodies[bid])[1])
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
        steps = []
        native_row = linear_row_of(definition) is not None
        bakeable = {f.Name for _, _, stack in bake_stacks(definition) for f in stack}
        for i, feat in enumerate(chain):
            step = step_of(feat, i)
            valid = feat.isValid() and not feat.Shape.isNull()
            step.update(active=i < at, tip=i + 1 == at, valid=valid, ops=[] if native_row else self.step_ops(feat),
                        error="" if valid else (feat.getStatusString() or "FreeCAD couldn't build this step"),
                        **bake_of(feat, bakeable))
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
            step.update(active=i < tips[s], tip=i + 1 == tips[s], valid=valid, ops=[], board=names[s] if names.count(names[s]) == 1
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

"""One board-kind layer for the worker (T267, H340).

Every board in a Napkin document is one of eight kinds:
  - "body": plain PartDesign::Body (standalone or inside an App::Part component)
  - "link": App::Link to a shared definition Body
  - "linear_station": one station (ArrayMember) of a PartDesign::LinearPattern row
  - "ortho_station": one station (ArrayMember) of a Draft Ortho Link Array
  - "point_station": one station (ArrayMember) of a Draft Point Link Array
  - "polar_station": one station of a PartDesign::PolarPattern row
  - "polar_link_station": one station of a Draft Polar Link Array
  - "mirror": Part::Mirroring

`BoardRef` is constructed per call from the live object and holds no cached shape or
placement across calls (A23: undo and recompute replace FreeCAD objects)."""
import json

import FreeCAD as App
import Part
from common import Frame, OpError, board_label


class ArrayMember:
    """Adapter presenting one station's board in a native row as a Napkin body (H317)."""

    TypeId = "Napkin::ArrayMember"
    SSRole = "body"
    ExpressionEngine = ()

    def __init__(self, model, arr, slot_idx, entry, part=None):
        self._model = model
        self.arr = arr
        self.slot_idx = slot_idx
        self._entry = entry
        self._part = part
        info = part if part is not None else entry
        self.BodyId = info["id"]
        self._label = info.get("label") or board_label(self.BodyId)
        self.SSArrayIndex = int(entry.get("index", slot_idx))
        self.SSArrayNudge = float(entry.get("nudge", 0.0))
        self.SSPulledFrom = info.get("pulled_from", "")
        self.Name = f"{arr.Name}#{self.BodyId}"
        self.Document = arr.Document

    @property
    def SSArray(self):
        return "" if self.BodyId == getattr(self.arr, "SSSource", "") else self.arr.Name

    @property
    def Label(self):
        return self._label

    @Label.setter
    def Label(self, value):
        self._label = value
        self._model._update_draft_member_field(self.arr, self.BodyId, "label", value)

    @property
    def SSHidden(self):
        info = self._part if self._part is not None else self._entry
        return bool(info.get("hidden", False))

    @SSHidden.setter
    def SSHidden(self, value):
        self._model._update_draft_member_field(self.arr, self.BodyId, "hidden", bool(value))

    @property
    def Visibility(self):
        return not self.SSHidden

    @property
    def LinkedObject(self):
        if row_answers(self.arr).on_host:
            return linear_host_body(self.arr)
        if self._part is not None:
            sub = self.arr.Document.getObject(self._part["body_name"])
            if sub is not None:
                return sub
        return self.arr.Base

    @property
    def Placement(self):
        local_pl = self._model.draft_slot_local_placement(self.arr, self.slot_idx, self._entry)
        if row_answers(self.arr).on_host:
            body = linear_host_body(self.arr)
            return body.Placement.multiply(local_pl) if body is not None else local_pl
        world_pl = self.arr.Placement.multiply(local_pl)
        if self._part is not None:
            sub = self.LinkedObject
            if sub is not None:
                world_pl = world_pl.multiply(sub.Placement)
        return world_pl

    @property
    def Shape(self):
        return BoardRef(self._model, self).world_shape()

    @property
    def InList(self):
        return []

    @property
    def OutList(self):
        return [self.LinkedObject] if self.LinkedObject is not None else []

    @property
    def PropertiesList(self):
        return ["BodyId", "SSRole", "SSArray", "SSArrayIndex", "SSArrayNudge", "SSHidden", "Placement", "Label"]

    def __eq__(self, other):
        return isinstance(other, ArrayMember) and self.arr.Name == other.arr.Name and self.BodyId == other.BodyId

    def __hash__(self):
        return hash((self.arr.Name, self.BodyId))

    def __repr__(self):
        return f"<ArrayMember {self.BodyId} in {self.arr.Name}[{self.slot_idx}]>"


class ArrayAssembly:
    """Adapter presenting one station's multi-Body App::Part component in a Draft Link Array as an assembly."""

    TypeId = "Napkin::ArrayAssembly"
    SSRole = "assembly"
    SSPose = None
    InList = ()

    def __init__(self, model, arr, slot_idx, entry, members, inner=None):
        """`inner`: the entry's record of a group inside the repeated one; None is the repeated group itself."""
        self._model = model
        self.arr = arr
        self.slot_idx = slot_idx
        self._entry = entry
        self.inner = inner
        self.AssemblyId = inner["id"] if inner else entry["assembly_id"]
        self.Label = (inner["label"] if inner else entry.get("assembly_label")) or self.AssemblyId
        self.SSKind = (inner or entry).get("kind") or "component"
        self.Name = f"{arr.Name}#asm#{self.AssemblyId}"
        self.Group = list(members)
        self.SSAnchor = getattr(members[0], "BodyId", "") or members[0].SSAnchor if members else ""
        self.SSPulledPiece = next((m.BodyId for m in members if getattr(m, "SSPulledFrom", "")), "")
        # a board and the pieces pulled off it are entered as one component; other boards as the group they were made
        self.one_board = sum(not getattr(m, "SSPulledFrom", "") for m in members) <= 1

    @property
    def outer(self):
        """The group of the same copy this one is in, or None when it's the repeated group itself."""
        if self.inner is None:
            return None
        return next((g for g in self._model.draft_row_assemblies(self.arr) if g._entry["id"] == self._entry["id"]
                     and (g.inner["body_name"] if g.inner else "") == self.inner.get("inside", "")), None)

    def __eq__(self, other):
        return isinstance(other, ArrayAssembly) and self.arr.Name == other.arr.Name and self.AssemblyId == other.AssemblyId

    def __hash__(self):
        return hash((self.arr.Name, self.AssemblyId))


# ---------- Row-level helpers ----------

def row_kind(obj):
    """Canonical row kind: 'linear', 'ortho', 'point', 'polar', 'polar_link', or None."""
    if obj is None or getattr(obj, "SSRole", "") != "array":
        return None
    ak = getattr(obj, "SSArrayKind", "")
    return ak if ak in ("linear", "ortho", "point", "polar", "polar_link") else None


def is_row(obj):
    """A row of any kind: a native FreeCAD array of its copies."""
    return row_kind(obj) is not None


# ---------- What a row's kind answers (H481, H492: worker-kinds.md, column 1 "how it moves") ----------

class RowAnswers:
    """One row kind's answers to the questions callers used to settle by testing SSRole/SSArrayKind (H481, H492).

    Every answer is required by the constructor, so a new kind can't leave one out; test_board_kinds.py checks each
    value is one this module and Model know.
    point_stations: a station is a Draft Point in the row's `Stations` compound (taking a copy out drops that point;
      the count is the live points).
    station: the board kind (`board_kind`) of one of its stations.
    on_host: the row is a feature inside a host PartDesign::Body, which carries its placement (`row_host`) and whose
      single-board copies made unique are counted beside `count_property`.
    position_on_host: `row_position` reads the host Body. Only the LinearPattern: a
      PolarPattern's position is read from its own Placement, as it was before H492.
    count_property: the property holding the number of regular slots (None: counted from the station points).
    step: how one slot follows the next: "pattern" (LinearPattern axis x gaps), "interval" (Draft IntervalX),
      "spacing" (the SSSpacing VarSet's IntervalX), "turn" (an angle about an axis: no linear step).
    empty_marks: which slots leave a dashed empty slot (A55): "deleted", "empty_slots" (unoccupied numbered slots) or
      "moved_or_deleted".
    off_axis: the Model method that turns the row into a Draft Point row before a copy moves off its axis (None: it
      stays as it is).
    piece_stacks: a separate piece pulled outside the row (Option) joins the row's outside stack. A LinearPattern's
      stays its own Body beside the row.
    nudges_along: a copy moved along the axis changes the row's own gaps instead of leaving it.
    recount: the Model method that changes its number of copies.
    drop: the Model method that deletes one of its copies, handing the row on when it was the first.
    vacate: the Model method that takes one slot out of the pattern and leaves every other copy where it is (None: the
      slot stays, empty).
    named_after: whose name the row's default label is made from: "host" (its host Body), "base" (the object it
      repeats), or None.
    label_suffix: the suffix after that name in the row's default label ("row" or "polar row").
    panel: the `object_properties.PanelValues` method that lists its Number, spacing and position.
    typed: {property: Model method called with (row, value) once a person has typed that property in the panel}.
    unlocked: properties the panel edits even while FreeCAD marks them read-only."""
    __slots__ = ("point_stations", "station", "on_host", "position_on_host", "count_property", "step",
                 "empty_marks", "off_axis", "piece_stacks", "nudges_along", "recount", "drop", "vacate", "named_after",
                 "label_suffix", "panel", "typed", "unlocked")

    def __init__(self, *, point_stations, station, on_host, position_on_host, count_property, step, empty_marks,
                 off_axis, piece_stacks, nudges_along, recount, drop, vacate, named_after, label_suffix, panel, typed,
                 unlocked):
        self.point_stations = point_stations
        self.station = station
        self.on_host = on_host
        self.position_on_host = position_on_host
        self.count_property = count_property
        self.step = step
        self.empty_marks = empty_marks
        self.off_axis = off_axis
        self.piece_stacks = piece_stacks
        self.nudges_along = nudges_along
        self.recount = recount
        self.drop = drop
        self.vacate = vacate
        self.named_after = named_after
        self.label_suffix = label_suffix
        self.panel = panel
        self.typed = typed
        self.unlocked = unlocked

    @property
    def is_link_array(self):
        """A Draft Link Array: the row object itself is what FreeCAD shows, its copies through VisibilityList."""
        return self.station is not None and not self.on_host

    def __repr__(self):
        return "RowAnswers(" + ", ".join(f"{k}={getattr(self, k)!r}" for k in self.__slots__) + ")"


STEPS = ("pattern", "interval", "spacing", "turn")
EMPTY_MARKS = ("deleted", "empty_slots", "moved_or_deleted")
NAMED_AFTER = ("host", "base", None)
LABEL_SUFFIXES = ("row", "polar row", None)

ROW_ANSWERS = {
    "linear": RowAnswers(point_stations=False, station="linear_station", on_host=True,
                         position_on_host=True, count_property="Occurrences", step="pattern", empty_marks="deleted",
                         off_axis="convert_linear_to_point", piece_stacks=False, nudges_along=True,
                         recount="_recount_linear", drop="_drop_linear_member", vacate="_remove_linear_slot",
                         named_after="host", label_suffix="row", panel="linear_array",
                         typed={"Offset": "respace_linear_row", "Length": "respace_linear_row"}, unlocked=()),
    "ortho": RowAnswers(point_stations=False, station="ortho_station", on_host=False,
                        position_on_host=False, count_property="NumberX", step="interval", empty_marks="empty_slots",
                        off_axis="convert_ortho_to_point", piece_stacks=True, nudges_along=False,
                        recount="_recount_ortho", drop="_drop_draft_member", vacate=None, named_after="base",
                        label_suffix="row", panel="draft_array", typed={}, unlocked=()),
    "point": RowAnswers(point_stations=True, station="point_station", on_host=False,
                        position_on_host=False, count_property=None, step="spacing", empty_marks="moved_or_deleted",
                        off_axis=None, piece_stacks=True, nudges_along=False, recount="_recount_point",
                        drop="_drop_draft_member", vacate=None, named_after="base", label_suffix="row",
                        panel="draft_array", typed={}, unlocked=()),
    "polar": RowAnswers(point_stations=False, station="polar_station", on_host=True,
                        position_on_host=False, count_property="Occurrences", step="turn", empty_marks="moved_or_deleted",
                        off_axis=None, piece_stacks=True, nudges_along=False, recount="_recount_polar",
                        drop="_drop_polar_member", vacate="_remove_polar_slot", named_after="host",
                        label_suffix="polar row", panel="polar_array", typed={"Angle": "spread_polar_row"},
                        unlocked=("Angle",)),   # FreeCAD locks it in Spacing mode (a slot missing)
    "polar_link": RowAnswers(point_stations=False, station="polar_link_station", on_host=False,
                             position_on_host=False, count_property="NumberPolar", step="turn",
                             empty_marks="moved_or_deleted", off_axis=None, piece_stacks=True, nudges_along=False,
                             recount="_recount_polar_link", drop="_drop_polar_member", vacate=None, named_after="base",
                             label_suffix="polar row", panel="polar_array", typed={"Angle": "spread_polar_row"},
                             unlocked=()),
}
NOT_A_ROW = RowAnswers(point_stations=False, station=None, on_host=False, position_on_host=False,
                       count_property=None, step=None, empty_marks=None, off_axis=None, piece_stacks=True, nudges_along=False,
                       recount=None, drop=None, vacate=None, named_after=None, label_suffix=None, panel=None, typed={},
                       unlocked=())


def row_answers(obj):
    """The row kind's answers for `obj`; `NOT_A_ROW` when it is not a row. A row kind with no entry in
    `ROW_ANSWERS` raises KeyError (loud, never a silent default)."""
    kind = row_kind(obj)
    return NOT_A_ROW if kind is None else ROW_ANSWERS[kind]


def linear_host_body(arr):
    """The PartDesign::Body owning a PartDesign::LinearPattern or PolarPattern row."""
    return arr.getParentGeoFeatureGroup() if arr is not None and hasattr(arr, "getParentGeoFeatureGroup") else None


def row_host(arr):
    """Object carrying a row's placement (host Body for LinearPattern/PolarPattern, else the row object itself)."""
    return linear_host_body(arr) if row_answers(arr).on_host else arr


def linear_row_of(body):
    """The PartDesign::LinearPattern or PolarPattern inside a host Body, or None."""
    for feature in getattr(body, "Group", ()):
        if row_answers(feature).on_host:
            return feature
    return None


def repeated_by(link):
    """What a linked copy repeats: the shared Body, a mirror image or another link. A copy of a board in a one-Body row
    points at the step the row's pattern repeats, since the Body is the whole row; its Body is in `SSCopyOf` (H872)."""
    return getattr(link, "SSCopyOf", None) or link.LinkedObject


def is_board_container(obj):
    return obj is not None and obj.TypeId == "PartDesign::Body" and hasattr(obj, "Tip")


def is_folder(obj):
    """A document group: it lists objects and doesn't use them."""
    return obj.TypeId == "App::DocumentObjectGroup"


def is_deleted(obj):
    """Deleted in Napkin; it stays in the file, hidden, only while something still builds from it."""
    return getattr(obj, "SSRole", "") == "deleted"


def is_board(obj):
    """A living board (not a shared definition, a deleted original or another helper object)."""
    return getattr(obj, "SSRole", "") == "body"


def is_definition(obj):
    """A shared Body that linked copies and rows repeat; no board of its own."""
    return getattr(obj, "SSRole", "") == "definition"


def is_assembly(obj):
    """A group of boards: an assembly, a component or a mirror group (T20, A53)."""
    return getattr(obj, "SSRole", "") == "assembly"


def is_row_host(obj):
    """The Body a PartDesign row repeats inside; it shows the whole row."""
    return getattr(obj, "SSRole", "") == "pattern-host"


def is_outside_feature(obj):
    """One step of an outside stack: a Part feature over a row, a component or an instance (A52)."""
    return getattr(obj, "SSRole", "") == "outside-feature"


def is_kept_source(obj):
    """No board of its own, only what others are built from: a deleted original or a hidden source."""
    return getattr(obj, "SSRole", "") in ("source", "deleted")


def is_component(obj):
    """An assembly whose boards share one App::Part, so copies repeat them together (A53)."""
    return getattr(obj, "SSRole", "") == "assembly" and getattr(obj, "SSKind", "") == "component"


def is_living_holder(obj):
    """A living board, an assembly, or the Body hosting a native row."""
    return getattr(obj, "SSRole", "") in ("body", "assembly", "pattern-host")


def is_array_assembly(obj):
    return isinstance(obj, ArrayAssembly)


# ---------- Placement, outside-stack & shape helpers ----------

def parent_placement(obj):
    """Accumulated placement of any enclosing App::Part containers (identity when at document root)."""
    grp = obj.getParentGeoFeatureGroup() if hasattr(obj, "getParentGeoFeatureGroup") else None
    if grp is None:
        return App.Placement()
    chain = []
    while grp is not None:
        chain.append(grp.Placement)
        grp = grp.getParentGeoFeatureGroup() if hasattr(grp, "getParentGeoFeatureGroup") else None
    pl = App.Placement()
    for p in reversed(chain):
        pl = pl.multiply(p)
    return pl


def outside_dependents(scope):
    # InList has an object once for each of its links to `scope`
    found = {obj.Name: obj for obj in scope.InList if getattr(obj, "SSOutsideScope", None) == scope}
    return list(found.values())


def outside_features(scope):
    return [obj for obj in outside_dependents(scope) if is_outside_feature(obj)]


def outside_pieces(scope):
    """The separate boards (Option) pulled outside `scope`."""
    return [obj for obj in outside_dependents(scope) if is_board(obj)]


def outside_base(feature):
    if feature.TypeId == "Part::Compound":
        return next(iter(feature.Links), None)
    return feature.Base


def outside_tip(scope):
    features = outside_features(scope)
    bases = {base.Name for feature in features if (base := outside_base(feature)) is not None}
    return next((feature for feature in features if feature.Name not in bases), None)


def outside_scope_of(obj):
    if isinstance(obj, ArrayMember):
        return obj.arr
    if (scope := getattr(obj, "SSOutsideScope", None)) is not None and obj.SSRole == "body":
        return scope
    owner = obj.getParentGeoFeatureGroup() if hasattr(obj, "getParentGeoFeatureGroup") else None
    if is_component(owner):
        return owner
    return obj if obj.TypeId == "App::Link" or in_mirrored_pair(obj) else None


def single_board_tip(obj):
    """Tip feature representing a single unpatterned board for a Body definition."""
    lp = linear_row_of(obj)
    if lp is not None and getattr(lp, "BaseFeature", None) is not None:
        return lp.BaseFeature
    return getattr(obj, "Tip", None)


def mirror_source_of(mirror):
    """The body a mirror reflects, stepping over mirror-input / mirror-placed-source wrappers."""
    s = mirror.Source
    if getattr(s, "SSRole", None) == "mirror-input":
        s = s.Links[0]
    if getattr(getattr(s, "Base", None), "SSPieces", False):
        # a mirror of a whole LinearPattern row, kept when the row became a row of its board and pieces (H665):
        # the board it reflects is the row's board
        entries = json.loads(getattr(s, "SSMembers", "") or "[]")
        name = next((e["parts"][0]["body_name"] for e in entries if e.get("parts")), "")
        return s.Document.getObject(name) if name else s
    return s.LinkedObject if getattr(s, "SSRole", "") == "mirror-placed-source" else s


def in_mirrored_pair(obj):
    """A mirrored board, or one a mirrored board reads: from outside, each side takes an edit of its own (A11b, I103)."""
    if obj.TypeId == "Part::Mirroring":
        return True
    readers = list(obj.InList)
    for reader in readers:
        if reader.TypeId == "Part::Mirroring" and getattr(reader, "SSRole", "") == "body":
            return True
        if getattr(reader, "SSRole", "") in ("mirror-input", "mirror-placed-source"):
            readers += reader.InList
    return False


def mirror_chain(obj):
    """(the mirrors from `obj` down to its original, the placed Body or link the last one reads)."""
    mirrors = []
    while getattr(obj, "TypeId", "") == "Part::Mirroring":
        mirrors.append(obj)
        obj = obj.Source
        if getattr(obj, "SSRole", "") == "mirror-input":
            obj = obj.Links[0]
    return mirrors, obj


def mirror_plane_of(mirror):
    pl = parent_placement(mirror)
    return pl.multVec(mirror.Base), pl.Rotation.multVec(mirror.Normal)


def native_world_shape(obj):
    lo = repeated_by(obj) if getattr(obj, "TypeId", "") == "App::Link" else None
    if lo is not None and (lp := linear_row_of(lo)) is not None and getattr(lp, "BaseFeature", None) is not None:
        base = lp.BaseFeature.Shape
        if base is None or base.isNull():
            return Part.Shape()
        shape = base.copy()
        shape.transformShape(obj.Placement.toMatrix(), True)
    else:
        shape = Part.getShape(obj)
    parent_pl = parent_placement(obj)
    if not parent_pl.isIdentity(1e-9) and shape is not None and not shape.isNull():
        shape = shape.copy()
        shape.transformShape(parent_pl.toMatrix(), True)
    return shape


def beside(obj):
    """The other boards of the same component, or of the same copy in a row of one."""
    if isinstance(obj, ArrayMember):
        parts = obj._entry.get("parts") or []
        return [ArrayMember(obj._model, obj.arr, obj.slot_idx, obj._entry, part=p) for p in parts if p["id"] != obj.BodyId]
    owner = obj.getParentGeoFeatureGroup() if hasattr(obj, "getParentGeoFeatureGroup") else None
    return [o for o in owner.Group if is_board(o) and o != obj] if is_component(owner) else []


def own_solids(solids, shape, others):
    """Which of an edited group's solids are the board of this `shape`: those it overlaps, unless another board of the
    group (`others()`, their shapes) fits one better, as when two boards overlap each other. A board cut in two keeps
    both pieces: each lies wholly in it."""
    def overlaps(solid, board):
        return solid.common(board).Volume if solid.BoundBox.intersect(board.BoundBox) else 0.0

    mine = [(solid, volume) for solid in solids if (volume := overlaps(solid, shape)) > 1e-3]
    if len(mine) < 2:
        return [solid for solid, _ in mine]
    others = [other for other in others() if not other.isNull()]

    def fit(solid, board, volume):          # how much of the solid is in the board, then how much of the board it fills
        return round(volume / solid.Volume, 4), volume / board.Volume

    return [solid for solid, volume in mine if all(
        fit(solid, shape, volume) >= fit(solid, other, overlaps(solid, other)) for other in others)]


def outside_member_shape(shape, tip, others=list):
    if shape.isNull():
        return shape
    # Station identities come from overlap with the placed upstream definitions.
    # FreeCAD can reorder its solids after a recompute or split one board into several.
    solids = own_solids(BoardRef(None, tip).world_shape().Solids, shape, others)
    if not solids:
        return Part.Shape()
    return solids[0] if len(solids) == 1 else Part.makeCompound(solids)


_outside_member_shape = outside_member_shape


def board_kind(obj):
    """Canonical kind string for any Napkin board object."""
    if isinstance(obj, ArrayMember):
        return row_answers(obj.arr).station
    t = getattr(obj, "TypeId", "")
    if t == "App::Link":
        return "link"
    if t == "Part::Mirroring":
        return "mirror"
    return "body"


# An external board can still follow a native row by expression after Make Unique.
# Its own kind determines how to detach it, even when its row is a LinearPattern.
DETACH_PLANS = {
    "body": "_detach_row_expressions",
    "link": "_detach_row_expressions",
    "mirror": "_detach_row_expressions",
    "linear_station": "_detach_linear_station",
    "ortho_station": "detach_draft_member",
    "point_station": "detach_draft_member",
    "polar_station": "_detach_polar_station",
    "polar_link_station": "detach_draft_member",
}

# The Model method that makes a board unique (worker-kinds.md, column 3). None: it shares nothing with another board.
UNIQUE_PLANS = {
    "body": None,
    "link": "_unique_link",
    "mirror": "_unique_mirror",
    "linear_station": "_unique_pattern_station",
    "ortho_station": "_unique_draft_station",
    "point_station": "_unique_draft_station",
    "polar_station": "_unique_pattern_station",
    "polar_link_station": "_unique_draft_station",
}

# The Model method that deletes a board (worker-kinds.md, column 4): a board that is its own object is marked deleted,
# and a native row drops one of its copies.
DELETE_PLANS = {
    "body": "_delete_board",
    "link": "_delete_board",
    "mirror": "_delete_board",
    "linear_station": "_delete_station",
    "ortho_station": "_delete_station",
    "point_station": "_delete_station",
    "polar_station": "_delete_station",
    "polar_link_station": "_delete_station",
}


class FeatureAnswers:
    """Where a feature goes on one kind of board (worker-kinds.md, column 6). Every answer is required.

    before_pattern: an inside feature goes before the row's own pattern, in the Body the row repeats.
    outside: where an outside feature goes: "after_pattern" (after the row's pattern in its host Body, A57), "stack"
      (Part features beside the row, A52), or "scope" (what the board is in decides: a component, an instance or the
      row it was pulled from; nowhere for a loose board).
    own_placement: the board is an object whose Placement an expression can read (a station's is worked out from its
      row, a mirror's from its source)."""
    __slots__ = ("before_pattern", "outside", "own_placement")

    def __init__(self, *, before_pattern, outside, own_placement):
        self.before_pattern = before_pattern
        self.outside = outside
        self.own_placement = own_placement


OUTSIDE_PLACES = ("after_pattern", "stack", "scope")

FEATURE_ANSWERS = {
    "body": FeatureAnswers(before_pattern=False, outside="scope", own_placement=True),
    "link": FeatureAnswers(before_pattern=False, outside="scope", own_placement=True),
    "mirror": FeatureAnswers(before_pattern=False, outside="scope", own_placement=False),
    "linear_station": FeatureAnswers(before_pattern=True, outside="after_pattern", own_placement=False),
    "ortho_station": FeatureAnswers(before_pattern=False, outside="stack", own_placement=False),
    "point_station": FeatureAnswers(before_pattern=False, outside="stack", own_placement=False),
    "polar_station": FeatureAnswers(before_pattern=True, outside="after_pattern", own_placement=False),
    "polar_link_station": FeatureAnswers(before_pattern=False, outside="stack", own_placement=False),
}


class ShownAnswers:
    """How Properties and the window show one kind of board (worker-kinds.md, column 5). Every answer is required.

    turns: Properties lists its own Yaw, Pitch and Roll, and a typed one turns it (a mirror turns with its original, a
      station with its row).
    position: Properties writes the placement, moves the mirror or station, or explains the polar constraint.
    Dimensions always edit BoardRef.definition. steps_back selects a shape step on that same definition (T312)."""
    __slots__ = ("turns", "steps_back", "position")

    def __init__(self, *, turns, steps_back, position):
        self.position = position
        self.turns = turns
        self.steps_back = steps_back


SHOWN_ANSWERS = {
    "body": ShownAnswers(turns=True, steps_back=True, position="placement"),
    "link": ShownAnswers(turns=True, steps_back=True, position="placement"),
    "mirror": ShownAnswers(turns=False, steps_back=True, position="mirror"),
    "linear_station": ShownAnswers(turns=False, steps_back=True, position="station"),
    "ortho_station": ShownAnswers(turns=False, steps_back=True, position="station"),
    "point_station": ShownAnswers(turns=False, steps_back=True, position="station"),
    "polar_station": ShownAnswers(turns=False, steps_back=True, position="polar"),
    "polar_link_station": ShownAnswers(turns=False, steps_back=True, position="polar"),
}

# The FreeCAD objects that hold boards: an assembly's group (T20) and a component's part (A53).
HOLDER_TYPES = ("App::DocumentObjectGroup", "App::Part")


# ---------- BoardRef ----------

class BoardRef:
    """Stateless view of one board reference in a Napkin document (H340)."""

    __slots__ = ("_model", "obj")

    def __init__(self, model, obj):
        self._model = model
        self.obj = obj

    @property
    def id(self):
        return getattr(self.obj, "BodyId", "")

    @property
    def kind(self):
        return board_kind(self.obj)

    @property
    def is_body(self):
        return self.kind == "body"

    @property
    def is_link(self):
        return self.kind == "link"

    @property
    def is_station(self):
        return isinstance(self.obj, ArrayMember)

    @property
    def is_linear_station(self):
        return self.kind == "linear_station"

    @property
    def is_pattern_station(self):
        return self.kind in ("linear_station", "polar_station")

    @property
    def is_plain_body(self):
        """A board that is its own PartDesign::Body (not a definition, source or holder)."""
        return self.kind == "body" and getattr(self.obj, "SSRole", "") == "body"

    @property
    def is_instance(self):
        return self.is_link or self.is_station

    @property
    def is_mirror(self):
        return self.kind == "mirror"

    @property
    def detach_plan(self):
        """Model method for detaching this board once row_slot confirms it is a copy."""
        return DETACH_PLANS[self.kind]

    @property
    def unique_plan(self):
        """Model method that makes this board unique, or None when it isn't linked to anything."""
        return UNIQUE_PLANS[self.kind]

    @property
    def holders(self):
        """The groups and components that list this object itself (a station's row is listed, not the station)."""
        return [g for g in self.obj.InList if g.TypeId in HOLDER_TYPES]

    @property
    def assemblies(self):
        """The holders that are Napkin assemblies or components (not a plain folder or a component's definition)."""
        return [g for g in self.holders if getattr(g, "SSRole", "") == "assembly"]

    @property
    def delete_plan(self):
        """Model method that deletes this board."""
        return DELETE_PLANS[self.kind]

    @property
    def features(self):
        """Where a feature on this board goes (`FeatureAnswers`)."""
        return FEATURE_ANSWERS[self.kind]

    @property
    def shown(self):
        """How Properties and the window show this board (`ShownAnswers`)."""
        return SHOWN_ANSWERS[self.kind]

    @property
    def motion_path(self):
        return "Base" if self.is_mirror else "Placement.Base"

    @property
    def label_target(self):
        return self.obj.arr if self.is_station else self.obj

    @property
    def mirror_source(self):
        return mirror_source_of(self.obj) if self.is_mirror else None

    @property
    def mirror_root(self):
        cur = self.obj
        while getattr(cur, "TypeId", "") == "Part::Mirroring":
            cur = mirror_source_of(cur)
        return BoardRef(self._model, cur)

    @property
    def mirror_plane(self):
        return mirror_plane_of(self.obj) if self.is_mirror else None

    @property
    def definition(self):
        """The PartDesign::Body whose features an edit changes."""
        obj = self.mirror_root.obj
        dfn = repeated_by(obj) if (isinstance(obj, ArrayMember) or getattr(obj, "TypeId", "") == "App::Link") else obj
        if getattr(dfn, "TypeId", "") == "App::Link":             # a linked board that is a row's part
            dfn = repeated_by(dfn)
        while getattr(dfn, "TypeId", "") == "Part::Mirroring":    # a mirror that is a row's part (A73, H665)
            dfn = mirror_source_of(dfn)
        if dfn is not None and not is_board_container(dfn) and hasattr(dfn, "getParentGeoFeatureGroup"):
            parent = dfn.getParentGeoFeatureGroup()
            if is_board_container(parent):
                return parent
        return dfn

    @property
    def parent_placement(self):
        return App.Placement() if self.is_station else parent_placement(self.obj)

    @property
    def world_placement(self):
        if self.is_station:
            return self.obj.Placement
        ppl = parent_placement(self.obj)
        return self.obj.Placement if ppl.isIdentity(1e-9) else ppl.multiply(self.obj.Placement)

    @property
    def placement_drives(self):
        """Its own Placement is its place in the world, so an expression elsewhere can follow it."""
        return self.features.own_placement and parent_placement(self.obj).isIdentity(1e-9)

    def _repeated(self):
        """(what this copy's features are in, the steps from the copy's own place into it). A copy of a repeated group's
        part can be a copy of a mirror image, then a board both in the group's Part, or of a linked board."""
        part, steps = self.obj, []

        def through(link):
            linked = repeated_by(link)
            if link.TypeId == "App::Link" and link.LinkTransform and is_board_container(link.LinkedObject):
                steps.append(("into", linked.Placement))     # a piece shared by linked copies keeps its own place (H788)
            return linked

        if self.is_instance:
            part = through(part)
        if getattr(part, "TypeId", "") == "Part::Mirroring":
            while part.TypeId == "Part::Mirroring":
                steps.append(("mirror", part.Base, part.Normal))
                part = mirror_source_of(part)
            steps.append(("into", part.Placement))
        if getattr(part, "TypeId", "") == "App::Link":
            part = through(part)
        if getattr(part, "TypeId", "").startswith("PartDesign::") and not is_board_container(part):
            part = part.getParentGeoFeatureGroup()       # a one-Body row's mirror image reads the feature its pattern repeats
        return part, steps

    @property
    def is_mirror_image(self):
        """A mirror, or a copy of one: a row of mirrored pairs repeats both sides."""
        return self.is_mirror or self.is_instance and getattr(self.obj.LinkedObject, "TypeId", "") == "Part::Mirroring"

    @property
    def placed_definition(self):
        """(the Body whose features an edit changes, this copy's world placement of it), or (None, None)."""
        copy = self.mirror_root
        dfn, steps = copy._repeated()
        if not is_board_container(dfn):
            return None, None
        place = copy.world_placement
        for step in steps:
            if step[0] == "into":
                place = place.multiply(step[1])
        return dfn, place

    @property
    def can_fit_native_bound(self):
        return self.is_body and parent_placement(self.obj).isIdentity(1e-9)

    @property
    def native_source_object(self):
        if self.is_pattern_station:
            return self.obj.arr.BaseFeature
        if self.is_station:
            return self.obj.LinkedObject
        return self.obj

    @property
    def row(self):
        if self.is_station:
            return self.obj.arr
        return self._model.row_slot(self.obj) if self._model is not None else None

    @property
    def row_host(self):
        r = self.row
        return row_host(r) if r is not None else None

    @property
    def outside_scope(self):
        return outside_scope_of(self.obj)

    @property
    def outside_frame(self):
        scope = self.outside_scope
        return row_host(scope) if scope is not None else None

    @property
    def outside_tip(self):
        if self.is_station:
            tip = outside_tip(self.obj.arr)
            if tip is not None:
                return tip
            if self.is_pattern_station:
                host = linear_host_body(self.obj.arr)
                if host is not None and host.Tip is not self.obj.arr:
                    return host
            return None
        scope = self.outside_scope if getattr(self.obj, "SSRole", "") == "body" else None
        return outside_tip(scope) if scope is not None else None

    @property
    def outside_mode(self):
        place = self.features.outside
        if place != "scope":
            return place
        if row_answers(getattr(self.obj, "SSOutsideScope", None)).on_host:
            return "after_pattern"
        return "stack" if self.outside_scope is not None else None

    def _station_base(self):
        """The shape a station's copy is made of, unplaced, and whether it is a feature's own handle."""
        obj = self.obj
        dfn = obj.LinkedObject
        tip = obj.arr.BaseFeature if row_kind(obj.arr) == "linear" else single_board_tip(dfn)
        if tip is not None and not tip.Shape.isNull():
            return tip.Shape, True
        return Part.getShape(dfn), False

    def upstream_shape(self):
        """Evaluated world shape of this single board/station beneath any outside stack."""
        obj = self.obj
        if isinstance(obj, ArrayMember):
            base = self._station_base()[0]
            if base is None or base.isNull():
                return Part.Shape()
            shape = base.copy()
            shape.transformShape(obj.Placement.toMatrix(), True)
            return shape
        return native_world_shape(obj)

    def world_shape(self):
        """Evaluated world shape of this single board/station, including any outside stack."""
        obj = self.obj
        others = lambda: [BoardRef(self._model, o).upstream_shape() for o in beside(obj)]
        if isinstance(obj, ArrayMember):
            shape = self.upstream_shape()
            outside = outside_tip(obj.arr)
            if outside is not None:
                return self._kept_overlap(shape, outside, others)
            if self.is_pattern_station:
                body = self.row_host
                if (body is not None and body.Tip is not obj.arr and not body.Shape.isNull()
                        and (self.is_linear_station or any(getattr(f, "SSOutsideTarget", "") for f in body.Group))):
                    return self._kept_overlap(shape, body, list)
            return shape
        shape = native_world_shape(obj)
        scope = outside_scope_of(obj) if getattr(obj, "SSRole", "") == "body" else None
        if scope is not None and (tip := outside_tip(scope)) is not None:
            if scope == obj and len((made := BoardRef(None, tip).world_shape()).Solids) == 1:
                return made.Solids[0]           # one board, one solid: no need to ask FreeCAD which is whose (H872)
            return _outside_member_shape(shape, tip, others)
        return shape

    def _overlap_inputs(self, tip):
        """(shape handles, placements) that are all a station's overlap search reads: its own copy and its
        neighbours', and the step made from outside. None when one of them can't be told apart by its handle."""
        obj = self.obj
        if getattr(tip, "SSRole", "") == "body" and (scope := outside_scope_of(tip)) is not None \
                and outside_tip(scope) is not None:
            return None
        shapes, places = [tip.Shape], [parent_placement(tip)]
        for other in [obj, *beside(obj)]:
            base, held = BoardRef(self._model, other)._station_base()
            if not held:
                return None
            shapes.append(base)
            places.append(other.Placement)
        return shapes, [(*p.Base, *p.Rotation.Q) for p in places]

    def _kept_overlap(self, shape, tip, others):
        """`_outside_member_shape` for a copy in a row, kept on the Model until something it reads changes (H811):
        the search is a FreeCAD boolean per solid, asked by Properties, the part files and every export. The handles
        are held, so a freed shape's address can't come back as another, and the caller gets a copy to change."""
        inputs = self._overlap_inputs(tip) if self._model is not None else None
        if inputs is None:
            return _outside_member_shape(shape, tip, others)
        shapes, places = inputs
        kept = self._model.overlaps.get(self.obj.BodyId)
        if kept is None or kept[1] != places or len(kept[0]) != len(shapes) \
                or not all(a.isSame(b) for a, b in zip(kept[0], shapes)):
            kept = self._model.overlaps[self.obj.BodyId] = (shapes, places,
                                                            _outside_member_shape(shape, tip, others))
        answer = kept[2]
        return answer.copy() if not answer.isNull() else Part.Shape()

    def visible_bounds(self):
        """World BoundBox from already-evaluated native .Shape without calling Part.getShape on links."""
        obj = self.obj
        if not obj.Visibility:
            return None
        if isinstance(obj, ArrayMember):
            tip = obj.arr.BaseFeature if row_kind(obj.arr) == "linear" else single_board_tip(obj.LinkedObject)
            shape = getattr(tip, "Shape", None)
            if shape is None or shape.isNull():
                return None
            placed = Part.Shape(shape)
            placed.Placement = obj.Placement.multiply(placed.Placement)
            return placed.BoundBox if placed.BoundBox.isValid() else None
        source = obj.LinkedObject if self.is_link else obj
        if source is None:
            return None
        is_container = source.TypeId == "App::Part"
        feature = source.Tip if is_container else source
        shape = getattr(feature, "Shape", None)
        if shape is None or shape.isNull():
            return None
        if is_container:
            shape = Part.Shape(shape)
            shape.Placement = obj.Placement.multiply(shape.Placement)
        elif obj is not source:
            shape = Part.Shape(shape)
            own = App.Placement() if obj.LinkTransform else source.Placement.inverse()
            shape.Placement = obj.Placement.multiply(own).multiply(shape.Placement)
        else:
            ppl = parent_placement(obj)
            if not ppl.isIdentity(1e-9):
                shape = Part.Shape(shape)
                shape.Placement = ppl.multiply(shape.Placement)
        return shape.BoundBox if shape.BoundBox.isValid() else None

    def shape_key(self):
        """Fast geometry cache key from FreeCAD's shape handles (~10 us)."""
        obj = self.obj
        scope = outside_scope_of(obj) if getattr(obj, "SSRole", "") == "body" else None
        if scope is not None and (tip := outside_tip(scope)) is not None:
            ppl = parent_placement(tip)
            return ("outside", obj.Name, tip.Shape.hashCode(),
                    (ppl.Base.x, ppl.Base.y, ppl.Base.z, *ppl.Rotation.Q))
        t = obj.TypeId
        if t == "Napkin::ArrayMember":
            pl = obj.Placement
            pl_key = (pl.Base.x, pl.Base.y, pl.Base.z, *pl.Rotation.Q)
            if row_kind(obj.arr) == "linear":
                lp = obj.arr
                body = linear_host_body(lp)
                bf = getattr(lp, "BaseFeature", None)
                tip = getattr(body, "Tip", None)
                return ("LM", lp.Name, obj.slot_idx, bf.Shape.hashCode() if bf is not None else 0,
                        tip.Shape.hashCode() if tip is not None else 0, pl_key)
            lo = obj.LinkedObject
            return ("AM", obj.arr.Name, obj.slot_idx,
                    BoardRef(self._model, lo).shape_key()[1:] if lo is not None else None, pl_key)
        if t == "App::Link":
            lo = obj.LinkedObject
            pl = obj.Placement
            ppl = parent_placement(obj)
            return ("L", obj.Name, BoardRef(self._model, lo).shape_key()[1:] if lo is not None else None,
                    (pl.Base.x, pl.Base.y, pl.Base.z, *pl.Rotation.Q),
                    (ppl.Base.x, ppl.Base.y, ppl.Base.z, *ppl.Rotation.Q))
        if t == "PartDesign::Body":
            tip = getattr(obj, "Tip", None)
            h = tip.Shape.hashCode() if tip is not None and not tip.Shape.isNull() else (
                obj.Shape.hashCode() if getattr(obj, "Shape", None) is not None else 0)
            pl = obj.Placement
            ppl = parent_placement(obj)
            return ("B", obj.Name, h,
                    (pl.Base.x, pl.Base.y, pl.Base.z, *pl.Rotation.Q),
                    (ppl.Base.x, ppl.Base.y, ppl.Base.z, *ppl.Rotation.Q))
        shp = getattr(obj, "Shape", None)
        pl = getattr(obj, "Placement", None)
        pl_key = (pl.Base.x, pl.Base.y, pl.Base.z, *pl.Rotation.Q) if pl is not None else None
        ppl = parent_placement(obj)
        return ("S", obj.Name, shp.hashCode() if shp is not None else 0,
                pl_key, (ppl.Base.x, ppl.Base.y, ppl.Base.z, *ppl.Rotation.Q))

    def held_shape(self):
        """The shape handle whose hashCode shape_key reads for this board."""
        obj = self.obj
        scope = outside_scope_of(obj) if getattr(obj, "SSRole", "") == "body" else None
        if scope is not None and (tip := outside_tip(scope)) is not None:
            return tip.Shape
        if self.is_instance:
            lo = obj.LinkedObject
            return BoardRef(self._model, lo).held_shape() if lo is not None else None
        if self.is_body:
            return getattr(getattr(obj, "Tip", None), "Shape", None)
        return getattr(obj, "Shape", None)

    def definition_frame(self):
        """(the object this board's features are in, the world -> its own Frame), through mirrors, a link or a row."""
        fr = Frame()
        obj = self.obj
        while getattr(obj, "TypeId", "") == "Part::Mirroring":
            fr.mirror(*mirror_plane_of(obj))
            obj = mirror_source_of(obj)
        copy = BoardRef(self._model, obj)
        if copy.is_station:
            fr.into(obj.Placement)
        elif copy.is_link or is_board_container(obj):
            ppl = parent_placement(obj)
            if not ppl.isIdentity(1e-9):
                fr.into(ppl)
            fr.into(obj.Placement)
        dfn, steps = copy._repeated()
        for step, *args in steps:
            getattr(fr, step)(*args)
        return dfn, fr

    def edit_frame(self):
        """Container that an inside edit lands in, and the world -> container Frame."""
        obj, fr = self.definition_frame()
        if not is_board_container(obj):
            raise OpError(f"'{obj.Label}' is not a Napkin board")
        return obj, fr

    def feature_target(self, *, outside=False):
        """Where a push goes: (definition_body, Frame, pattern_or_None)."""
        body, fr = self.edit_frame()
        pattern = self.obj.arr if self.features.before_pattern or (outside and self.is_pattern_station) else None
        return body, fr, pattern

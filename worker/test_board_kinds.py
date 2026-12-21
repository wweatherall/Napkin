"""H481, H492, H493, H494, H495, H496, H497: every board kind and row kind answers the questions callers ask of it (worker-kinds.md).

A kind that doesn't answer fails here, loudly, not silently inside a model. Plain objects stand in for FreeCAD's."""
import os
import sys
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_load  # noqa: F401
from board_kinds import (ArrayMember, BoardRef, DELETE_PLANS, DETACH_PLANS, FEATURE_ANSWERS, GHOSTS, HOLDER_TYPES,
                         LABEL_SUFFIXES, NAMED_AFTER, NOT_A_ROW,
                         OUTSIDE_PLACES, ROW_ANSWERS, SHOWN_ANSWERS, STEPS, UNIQUE_PLANS, FeatureAnswers, RowAnswers,
                         ShownAnswers, board_kind, is_native_row, is_row, row_answers, row_kind)
from common import OpError
from model import Model
from object_properties import PanelValues, can_turn_board, editable, turn_rotation_row

passed = failed = 0


def check(label, cond, detail=""):
    global passed, failed
    passed, failed = (passed + 1, failed) if cond else (passed, failed + 1)
    print(("PASS " if cond else "FAIL ") + label + ("" if cond else f"  {detail}"), flush=True)


KINDS = ("body", "link", "mirror", "linear_station", "ortho_station", "point_station", "polar_station",
         "polar_link_station")


def row(kind):
    if kind == "legacy":
        return NS(SSRole="array", SSArrayKind="")
    return NS(SSRole="array", SSArrayKind=kind)


def station(kind):
    member = object.__new__(ArrayMember)
    member.arr = row(kind)
    return member


# Every row kind row_kind() can return has an answer for each column.
for kind in ("linear", "ortho", "point", "polar", "polar_link", "legacy"):
    obj = row(kind)
    check(f"row kind {kind} is named", row_kind(obj) == kind, row_kind(obj))
    answers = row_answers(obj)
    check(f"row kind {kind} answers the yes/no columns",
          all(isinstance(getattr(answers, c), bool) for c in ("native", "point_stations", "on_host",
                                                               "position_on_host", "piece_stacks", "nudges_along")), answers)
    check(f"row kind {kind} names a station kind", answers.station in KINDS, answers.station)
    check(f"row kind {kind} names a step", answers.step in STEPS, answers.step)
    check(f"row kind {kind} names where it leaves ghosts", answers.ghosts in GHOSTS, answers.ghosts)
    check(f"row kind {kind} names how it drops a copy", answers.drop is None if not answers.native
          else callable(getattr(Model, answers.drop, None)), answers.drop)
    check(f"row kind {kind} names how a slot leaves its pattern", answers.vacate is None if not answers.on_host
          else callable(getattr(Model, answers.vacate, None)), answers.vacate)
    check(f"row kind {kind}'s count property is a name or the station points",
          (answers.count_property is None) == answers.point_stations and
          (answers.count_property is None or isinstance(answers.count_property, str)), answers.count_property)
    for column in ("off_axis", "recount"):
        method = getattr(answers, column)
        check(f"row kind {kind}'s {column} is a Model method or none",
              method is None or callable(getattr(Model, method, None)), method)
    check(f"row kind {kind} names what its label comes from", answers.named_after in NAMED_AFTER, answers.named_after)
    check(f"row kind {kind} names its default label suffix", answers.label_suffix in LABEL_SUFFIXES, answers.label_suffix)
    check(f"row kind {kind} has a panel section", callable(getattr(PanelValues, answers.panel, None)), answers.panel)
    check(f"row kind {kind}'s typed properties name Model methods",
          all(callable(getattr(Model, method, None)) for method in answers.typed.values()), answers.typed)
    check(f"row kind {kind} is a row", is_row(obj))
    check(f"row kind {kind} recounts if native", (answers.recount is not None) == answers.native, answers.recount)
check("the table covers the kinds row_kind() names", set(ROW_ANSWERS) == {"linear", "ortho", "point", "polar", "polar_link", "legacy"})
check("a non-row answers 'not a row'", row_answers(None) is NOT_A_ROW and row_answers(NS(SSRole="body")) is NOT_A_ROW)
check("a non-row is not a row", not is_row(None) and not is_row(NS(SSRole="body")) and not is_native_row(None))

# The columns' values.
check("only the legacy row is not native", [k for k, v in ROW_ANSWERS.items() if not v.native] == ["legacy"])
check("only the point row's stations are points", [k for k, v in ROW_ANSWERS.items() if v.point_stations] == ["point"])
check("the PartDesign rows sit in a host Body", [k for k, v in ROW_ANSWERS.items() if v.on_host] == ["linear", "polar"])
check("only the LinearPattern reads its position from the host",
      [k for k, v in ROW_ANSWERS.items() if v.position_on_host] == ["linear"])
check("the polar rows turn", [k for k, v in ROW_ANSWERS.items() if v.step == "turn"] == ["polar", "polar_link"])
check("linear and ortho rows become point rows off their axis",
      {k: v.off_axis for k, v in ROW_ANSWERS.items() if v.off_axis} ==
      {"linear": "convert_linear_to_point", "ortho": "convert_ortho_to_point"})
check("only a linear row nudges its own gaps", [k for k, v in ROW_ANSWERS.items() if v.nudges_along] == ["linear"])

check("the Draft rows are shown as link arrays",
      [k for k, v in ROW_ANSWERS.items() if v.is_link_array] == ["ortho", "point", "polar_link"] and not NOT_A_ROW.is_link_array)
check("only a PolarPattern's Angle is edited while FreeCAD locks it",
      {k: v.unlocked for k, v in ROW_ANSWERS.items() if v.unlocked} == {"polar": ("Angle",)})
locked = {"getEditorMode": lambda p: ["ReadOnly"], "getPropertyStatus": lambda p: []}
check("the panel edits that Angle and no other locked value",
      [(k, p) for k in ROW_ANSWERS for p in ("Angle", "Offset") if editable(NS(**vars(row(k)), **locked), p)] == [("polar", "Angle")])
for kind, answers in ROW_ANSWERS.items():
    calls = []
    values = NS(**{method: lambda arr, first, name=method: calls.append(name)
                   for method in ("linear_array", "polar_array", "draft_array", "legacy_array")})
    PanelValues.array(values, row(kind), None)
    check(f"the panel lists a {kind} row with {answers.panel}", calls == [answers.panel], calls)

check("only a linear row keeps a separate piece out of the stack", [k for k, v in ROW_ANSWERS.items() if not v.piece_stacks] == ["linear"])
check("a separate piece beside an instance stacks", NOT_A_ROW.piece_stacks)

# A new kind can't leave a column out: the constructor needs every answer.
try:
    RowAnswers(native=True, point_stations=False)
    check("an entry missing a column can't be made", False)
except TypeError:
    check("an entry missing a column can't be made", True)

# A row kind the table doesn't know raises, never defaults.
unknown_row = NS(SSRole="array", SSArrayKind="linear")
saved_linear = ROW_ANSWERS.pop("linear")
try:
    row_answers(unknown_row)
    check("a row kind with no entry raises", False)
except KeyError:
    check("a row kind with no entry raises", True)
finally:
    ROW_ANSWERS["linear"] = saved_linear

# Board kinds: each station kind and each plain kind is named, and is_plain_body asks, not tests.
for kind, expect in (("linear", "linear_station"), ("ortho", "ortho_station"), ("point", "point_station"),
                     ("polar", "polar_station"), ("polar_link", "polar_link_station"), ("legacy", "point_station")):
    check(f"station of a {kind} row is {expect}", board_kind(station(kind)) == expect, board_kind(station(kind)))
plain = BoardRef(None, NS(TypeId="PartDesign::Body", SSRole="body"))
definition = BoardRef(None, NS(TypeId="PartDesign::Body", SSRole="definition"))
link = BoardRef(None, NS(TypeId="App::Link", SSRole="body"))
mirror = BoardRef(None, NS(TypeId="Part::Mirroring", SSRole="body"))
check("a plain board is_plain_body", plain.is_plain_body)
check("a definition is not", not definition.is_plain_body)
check("a link is not", not link.is_plain_body)
check("a mirror is not", not mirror.is_plain_body)
check("a station is not", not BoardRef(None, station("linear")).is_plain_body)

# Check the actual dispatch for each kind of row copy, including a made-unique board in a native row.
check("every board kind has a detach plan", set(DETACH_PLANS) == set(KINDS))
external = NS(TypeId="PartDesign::Body", SSRole="body", SSArray="LinearPattern")
for obj, method in ((external, "_detach_row_expressions"), (link.obj, "_detach_row_expressions"),
                    (mirror.obj, "_detach_row_expressions"), (station("linear"), "_detach_linear_station"),
                    (station("ortho"), "detach_draft_member"), (station("point"), "detach_draft_member"),
                    (station("polar"), "_detach_polar_station"), (station("polar_link"), "detach_draft_member")):
    calls = []
    model = NS(board=lambda member: BoardRef(None, member))
    setattr(model, method, calls.append)
    Model.detach_array_member(model, obj)
    kind = board_kind(obj)
    check(f"{kind} detaches with {method}", callable(getattr(Model, method, None))
          and len(calls) == 1 and calls[0] is obj)

# Make unique: every kind names its method, or says it shares nothing, and the op calls the one it names.
check("every board kind has a make-unique plan", set(UNIQUE_PLANS) == set(KINDS))
check("only a link or a station can be made unique",
      {k for k, v in UNIQUE_PLANS.items() if v is None} == {"body", "mirror"}, UNIQUE_PLANS)
for obj in (plain.obj, link.obj, mirror.obj, *(station(k) for k in ("linear", "ortho", "point", "polar", "polar_link"))):
    ref = BoardRef(None, obj)
    plan = UNIQUE_PLANS[ref.kind]
    calls = []
    model = NS(body=lambda t, o=obj: o, pulled_pieces=lambda o: [], _loose_pieces=lambda o: [], board=lambda t, r=ref: r,
               assembly_of=lambda o: None, linked_instances=lambda o: [], doc=NS(recompute=lambda: None))
    if plan is None:
        try:
            Model.op_make_unique(model, {"targets": ["b1"]})
            check(f"{ref.kind} is refused", False)
        except OpError as e:
            check(f"{ref.kind} is refused", "isn't linked to anything" in str(e), e)
        continue
    setattr(model, plan, lambda r, targets, assembly, siblings: calls.append(r) or ["b1"])
    made = Model.op_make_unique(model, {"targets": ["b1"]})
    check(f"{ref.kind} is made unique by {plan}", callable(getattr(Model, plan, None)) and calls == [ref]
          and made == ["b1"], (calls, made))
saved_link = UNIQUE_PLANS.pop("link")
try:
    link.unique_plan
    check("a board kind with no make-unique plan raises", False)
except KeyError:
    check("a board kind with no make-unique plan raises", True)
finally:
    UNIQUE_PLANS["link"] = saved_link

# Holders: the groups and components that list a board, not the features and links that use it.
holders = [NS(TypeId=t) for t in HOLDER_TYPES]
held = BoardRef(None, NS(TypeId="PartDesign::Body", InList=[NS(TypeId="App::Link"), *holders, NS(TypeId="Part::Cut")]))
check("a board's holders are its groups and components", held.holders == holders, held.holders)
check("a loose board has no holder", BoardRef(None, NS(TypeId="PartDesign::Body", InList=[])).holders == [])

# The assemblies among them: a plain folder and a component's definition part are holders, not assemblies.
assembly, component = (NS(TypeId=t, SSRole="assembly") for t in HOLDER_TYPES)
held = BoardRef(None, NS(InList=[NS(TypeId="App::DocumentObjectGroup"), assembly,
                                 NS(TypeId="App::Part", SSRole="component-definition"), component]))
check("a board's assemblies leave out folders and definitions", held.assemblies == [assembly, component], held.assemblies)

# Delete: every kind names its method, and the op calls the one it names.
check("every board kind has a delete plan", set(DELETE_PLANS) == set(KINDS))
for obj in (plain.obj, link.obj, mirror.obj, *(station(k) for k in ("linear", "ortho", "point", "polar", "polar_link"))):
    ref = BoardRef(None, obj)
    expect = "_delete_station" if ref.is_station else "_delete_board"
    calls = []
    model = NS(bodies=lambda o=obj: {"b1": o}, board=lambda t, r=ref: r, forget_drawing_outlines=lambda drawings: None,
               doc=NS(recompute=lambda: None), remove_unneeded=lambda: None)
    for method in ("_delete_board", "_delete_station"):
        setattr(model, method, lambda r, targets, name=method: calls.append((name, r)) or {})
    Model.op_delete(model, {"targets": ["b1"]})
    check(f"{ref.kind} is deleted by {expect}",
          callable(getattr(Model, expect, None)) and calls == [(expect, ref)], calls)
saved_link = DELETE_PLANS.pop("link")
try:
    link.delete_plan
    check("a board kind with no delete plan raises", False)
except KeyError:
    check("a board kind with no delete plan raises", True)
finally:
    DELETE_PLANS["link"] = saved_link

# Where a feature goes: every kind answers, and feature_target / outside_mode / placement_drives use its answer.
check("every board kind says where a feature goes", set(FEATURE_ANSWERS) == set(KINDS))
check("every outside place is one BoardRef knows", all(a.outside in OUTSIDE_PLACES for a in FEATURE_ANSWERS.values()))
check("native pattern stations' inside features go before the pattern",
      [k for k, a in FEATURE_ANSWERS.items() if a.before_pattern] == ["linear_station", "polar_station"])
for kind, place in (("linear", "after_pattern"), ("polar", "after_pattern"), ("ortho", "stack"), ("point", "stack"),
                    ("polar_link", "stack")):
    ref = BoardRef(None, station(kind))
    check(f"outside a {kind} station is {place}", ref.outside_mode == place, ref.outside_mode)
    check(f"a {kind} station has no Placement to follow", not ref.placement_drives)
for label, obj, place in (
        ("a loose board", NS(TypeId="PartDesign::Body", SSRole="body"), None),
        ("a linked instance", NS(TypeId="App::Link", SSRole="body"), "stack"),
        ("a piece pulled from a linear row", NS(TypeId="PartDesign::Body", SSRole="body", SSOutsideScope=row("linear")), "after_pattern"),
        ("a piece pulled from a point row", NS(TypeId="PartDesign::Body", SSRole="body", SSOutsideScope=row("point")), "stack")):
    check(f"outside {label} is {place}", BoardRef(None, obj).outside_mode == place, BoardRef(None, obj).outside_mode)
check("a Body's and a link's Placement can be followed, a mirror's can't",
      (plain.placement_drives, link.placement_drives, mirror.placement_drives) == (True, True, False))
saved_link = FEATURE_ANSWERS.pop("link")
try:
    link.outside_mode
    check("a board kind that doesn't say where a feature goes raises", False)
except KeyError:
    check("a board kind that doesn't say where a feature goes raises", True)
finally:
    FEATURE_ANSWERS["link"] = saved_link
try:
    FeatureAnswers(before_pattern=True, outside="stack")
    check("a feature entry missing an answer can't be made", False)
except TypeError:
    check("a feature entry missing an answer can't be made", True)

# How a board is shown: every kind answers, and Properties asks it.
check("every board kind says how it is shown", set(SHOWN_ANSWERS) == set(KINDS))
check("a body or link has its own angles", [k for k, a in SHOWN_ANSWERS.items() if a.turns] == ["body", "link"])
check("all board kinds show their shared shape steps", all(a.steps_back for a in SHOWN_ANSWERS.values()))
check("each board kind names its position owner", {k: a.position for k, a in SHOWN_ANSWERS.items()} == {
    "body": "placement", "link": "placement", "mirror": "mirror", "linear_station": "station",
    "ortho_station": "station", "point_station": "station", "polar_station": "polar", "polar_link_station": "polar"})
loose = NS(board=lambda o: BoardRef(None, o), row_slot=lambda o: None, arrays_of=lambda o: [])
for ref in (plain, link, mirror, *(BoardRef(None, station(k)) for k in ROW_ANSWERS)):
    check(f"Properties {'turns' if ref.shown.turns else 'does not turn'} a {ref.kind}",
          can_turn_board(loose, ref.obj) == ref.shown.turns)
check("a feature has no board angles", turn_rotation_row(NS(TypeId="PartDesign::Pad"), "Placement.Yaw") is None)
saved_link = SHOWN_ANSWERS.pop("link")
try:
    link.shown
    check("a board kind that doesn't say how it is shown raises", False)
except KeyError:
    check("a board kind that doesn't say how it is shown raises", True)
finally:
    SHOWN_ANSWERS["link"] = saved_link
try:
    ShownAnswers(turns=True)
    check("a shown entry missing an answer can't be made", False)
except TypeError:
    check("a shown entry missing an answer can't be made", True)

# What goes with the last thing that used it, and what stays.
for kind in ROW_ANSWERS:
    check(f"an unused {kind} row {'stays' if ROW_ANSWERS[kind].native else 'goes'}",
          Model._removable(NS(TypeId="App::FeaturePython", **vars(row(kind)))) == (not ROW_ANSWERS[kind].native))
for label, obj, goes in (("board", plain.obj, False), ("assembly", assembly, False), ("component", component, False),
                         ("row's host Body", NS(TypeId="PartDesign::Body", SSRole="pattern-host"), False),
                         ("folder", NS(TypeId="App::DocumentObjectGroup"), False), ("definition", definition.obj, True),
                         ("feature", NS(TypeId="PartDesign::Pad"), True)):
    check(f"an unused {label} {'goes' if goes else 'stays'}", Model._removable(obj) == goes)

print(f"BOARD KINDS TESTS: {passed} passed, {failed} failed", flush=True)
sys.exit(1 if failed else 0)

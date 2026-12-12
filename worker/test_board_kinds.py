"""H481: every board kind and row kind answers the questions callers ask of it (worker-kinds.md).

A kind that doesn't answer fails here, loudly, not silently inside a model. Plain objects stand in for FreeCAD's."""
import os
import sys
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_load  # noqa: F401
from board_kinds import (ArrayMember, BoardRef, NOT_A_ROW, ROW_ANSWERS, RowAnswers, board_kind, row_answers, row_kind)

passed = failed = 0


def check(label, cond, detail=""):
    global passed, failed
    passed, failed = (passed + 1, failed) if cond else (passed, failed + 1)
    print(("PASS " if cond else "FAIL ") + label + ("" if cond else f"  {detail}"), flush=True)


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
    check(f"row kind {kind} answers every column",
          all(isinstance(getattr(answers, c), bool) for c in RowAnswers.__slots__), answers)
check("the table covers the kinds row_kind() names", set(ROW_ANSWERS) == {"linear", "ortho", "point", "polar", "polar_link", "legacy"})
check("a non-row answers 'not a row'", row_answers(None) is NOT_A_ROW and row_answers(NS(SSRole="body")) is NOT_A_ROW)

# The columns' values.
check("only the legacy row is not native", [k for k, v in ROW_ANSWERS.items() if not v.native] == ["legacy"])
check("only the point row's stations are points", [k for k, v in ROW_ANSWERS.items() if v.point_stations] == ["point"])

# A row kind the table doesn't know raises, never defaults.
unknown_row = NS(SSRole="array", SSArrayKind="linear")
ROW_ANSWERS.pop("linear")
try:
    row_answers(unknown_row)
    check("a row kind with no entry raises", False)
except KeyError:
    check("a row kind with no entry raises", True)
finally:
    ROW_ANSWERS["linear"] = RowAnswers(native=True, point_stations=False)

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

print(f"BOARD KINDS TESTS: {passed} passed, {failed} failed", flush=True)
sys.exit(1 if failed else 0)

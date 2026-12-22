"""Shared by 99_outside_edits_mirrored.py and 99_outside_edits_mirror_original.py. Each side of a mirrored pair takes an edit of its own from outside, as a copy in a row does (A11b, I103): the other side
stays as it was, whichever is the original, and the edit stays on its side through what can happen to the pair."""
from scenario.context import face
from scenario.outside_edits import TOP, board, check_kind

X = 300


def cuts(bid, at):
    end = dict(face=face(bid, [0, 1, 0], at(120, 130, 26)))
    return {"face pushed in": dict(type="push_pull", target=end, distance=-4),
            "face pulled out": dict(type="push_pull", target=end, distance=4)}


def check(ctx, kind, original):
    mirror = lambda source, made: dict(id="m", type="mirror", targets=[source], new_ids=[made], group="mg",
                                       plane=dict(point=[X, 0, 0], normal=[1, 0, 0]))
    whole = ["rail", "rail2"]
    after = [
        ("the pair turned", [dict(id="x", type="rotate", targets=whole, centre=[0, 0, 0], axis=TOP, angle=30)], True),
        ("the pair moved", [dict(id="x", type="move", targets=whole, selection=True, vector=[15, 25, 5])], True),
        ("the pair ungrouped", [dict(id="x", type="ungroup", targets=whole)], True),
        ("the pair mirrored again", [dict(id="x", type="mirror", targets=whole, new_ids=["rail4", "cap4"], group="mg2",
                                         plane=dict(point=[0, 500, 0], normal=[0, 1, 0]))], True),
        ("the original copied", [dict(id="x", type="move", targets=["rail"], vector=[0, 200, 0], copy=True,
                                      new_ids=["rail4"])], True),
    ]
    x = 100 if original == "rail" else 2 * X - 140
    base = board(original, x, 20) + [mirror(original, "rail2" if original == "rail" else "rail")]
    check_kind(ctx, kind, base, row=False, mirror_x=X, more_edits=cuts, more_after=after)

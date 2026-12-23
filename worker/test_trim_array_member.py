"""H791: a Trim whose targets include an array member (a station of a LinearPattern row) is cut, not refused with
an AttributeError. The first two boards of a rail row cut the row's third board (a station of the same row), and a
plain board between them takes the individual-target path.

  freecadcmd worker/test_trim_array_member.py        (TESTDIR=<folder> for its files)"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_native_common import R, check
from session import Session


def _box(bid, x, y, z, w, d, h):
    rect = f"{bid}_rect"
    return [
        {"id": rect, "type": "rect", "plane": {"origin": [x, y, z], "normal": [0, 0, 1]}, "size": [w, d]},
        {"id": f"{bid}_pad", "type": "new_board", "target": {"rect": rect}, "distance": h, "body": bid},
    ]


def _ops():
    ops = []
    # Rail row: three rails along y, 40 mm apart on 50 mm rails, so each overlaps the next (a LinearPattern).
    ops += _box("h791_rail0", 40, 340, 10, 240, 50, 20)
    ops += [dict(id="h791_rail_row", type="move", targets=["h791_rail0"], vector=[0, 40, 0],
                 copy=True, count=2, new_ids=["h791_rail1", "h791_rail2"])]
    # A plain board overlapping rail0 (y 330..350), between the cutters and the row's third board.
    ops += _box("h791_plain", 40, 330, 10, 240, 20, 20)
    return ops


def _volume(s, bid):
    return s.model.world_shape(s.model.body(bid)).Volume


base = _ops()
targets = ["h791_rail0", "h791_rail1", "h791_plain", "h791_rail2"]
with_trim = dict(id="h791_trim", type="solid", kind="trim", targets=targets, follow=True)

s = Session("")
s.sync(base)
before = {bid: _volume(s, bid) for bid in ["h791_rail0", "h791_rail1", "h791_rail2", "h791_plain"]}
s.sync(base + [with_trim])
status = s.status()[-1]
check("trim with an array member among its targets is not refused", status.get("status") == "ok", status)
check("the array member (rail2) is cut",
      status.get("status") == "ok" and _volume(s, "h791_rail2") < before["h791_rail2"] - 1e-3,
      (before["h791_rail2"], _volume(s, "h791_rail2")))
check("the cut member is one valid solid",
      len(s.model.world_shape(s.model.body("h791_rail2")).Solids) == 1, "")
check("the cutters are untouched",
      abs(_volume(s, "h791_rail0") - before["h791_rail0"]) < 1e-3
      and abs(_volume(s, "h791_rail1") - before["h791_rail1"]) < 1e-3,
      (before["h791_rail0"], _volume(s, "h791_rail0"), before["h791_rail1"], _volume(s, "h791_rail1")))

# Undo: a sync without the Trim takes the cut back.
s.sync(base)
check("undo restores the array member", abs(_volume(s, "h791_rail2") - before["h791_rail2"]) < 1e-3,
      (before["h791_rail2"], _volume(s, "h791_rail2")))
s.close()

print(f"\nTRIM ARRAY MEMBER TESTS: {R[0]} passed, {R[1]} failed", flush=True)   # flush: sys.exit in freecadcmd drops buffered output
sys.exit(1 if R[1] else 0)

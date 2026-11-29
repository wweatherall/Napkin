"""H232: native face attachment follows in-face drawing moves through Push/Pull, undo and reopen."""
import os
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_load
from common import vec
from session import Session
from test_link import Checks


checks = Checks("DRAWING MOVE")
check = checks.check


def face(body="board", point=(10, 10, 20), normal=(0, 0, 1)):
    return {"on": {"body": body, "point": list(point), "normal": list(normal)}}


def move(vector, targets=("profile",), oid="move"):
    return dict(id=oid, type="move", targets=list(targets), vector=list(vector), selection=True)


def apply(session, ops):
    session.sync(ops)
    return all(entry["status"] == "ok" for entry in session.status())


def owner(session, identity="profile"):
    obj = session.model.drawing(identity)
    return None if obj is None else obj.OnBody


def volume(session, body="board"):
    return session.model.world_shape(session.model.body(body)).Volume


base = [
    dict(id="stock", type="rect", plane=dict(origin=[0, 0, 0], normal=[0, 0, 1]), size=[100, 100]),
    dict(id="solid", type="new_board", target=dict(rect="stock"), body="board", distance=20),
]
rect = dict(id="profile", type="rect", plane=face(), size=[20, 15])
push = dict(id="push", type="push_pull", target=dict(rect="profile"), distance=-5)
inside = move((30, 25, 0))

with TemporaryDirectory(dir=os.environ.get("TESTDIR")) as folder:
    path = os.path.join(folder, "drawing.FCStd")
    s = Session(path)
    ops = base + [rect]
    check("In-plane move retains the original owner and updates native Placement",
          apply(s, ops + [inside]) and owner(s) == "board"
          and s.model.drawing("profile").Placement.Base.isEqual(vec([40, 35, 20]), 1e-6), s.status())
    check("Push/Pull cuts the moved footprint on the original board",
          apply(s, ops + [inside, push]) and abs(volume(s) - 198500) < 1e-6
          and s.model.world_shape(s.model.body("board")).isInside(vec([15, 15, 18]), 1e-6, False)
          and not s.model.world_shape(s.model.body("board")).isInside(vec([45, 40, 18]), 1e-6, False), s.status())
    check("Undo restores the moved drawing and its owner after a push",
          apply(s, ops + [inside]) and owner(s) == "board", s.status())

    for label, vector in [
        ("away from the plane", (0, 0, 2)),
        ("onto the opposite face", (0, 0, -20)),
        ("beyond the edge", (105, 0, 0)),
        ("partly over the edge", (75, 0, 0)),
    ]:
        check(f"Moving {label} detaches the drawing",
              apply(s, ops + [move(vector)]) and owner(s) == "", s.status())
    coplanar = base + [
        dict(id="copy", type="move", targets=["board"], vector=[120, 0, 0], copy=True, new_ids=["copyboard"])
    ]
    check("A different board's coplanar face cannot keep the attachment",
          apply(s, coplanar + [rect, move((120, 0, 0))]) and owner(s) == "", s.status())
    check("An exactly edge-aligned drawing stays attached",
          apply(s, ops + [move((70, 0, 0))]) and owner(s) == "board", s.status())
    check("Undo restores a detached drawing's owner and original placement",
          apply(s, ops + [move((105, 0, 0))]) and apply(s, ops) and owner(s) == "board"
          and s.model.drawing("profile").Placement.Base.isEqual(vec([10, 10, 20]), 1e-6), s.status())
    check("A second move back to the original face does not reattach",
          apply(s, ops + [move((105, 0, 0)), move((-105, 0, 0), oid="return")]) and owner(s) == "", s.status())
    check("Moving a board with its drawing preserves their relative placement",
          apply(s, ops + [move((150, 0, 40), ("board", "profile"))]) and owner(s) == "board", s.status())

    s.sync(ops + [inside])
    s.save()
    s.close()
    s = Session(path)
    check("Reopen restores the moved drawing's saved native owner and placement",
          owner(s) == "board" and s.model.drawing("profile").Placement.Base.isEqual(vec([40, 35, 20]), 1e-6))
    check("Push/Pull can extrude the attached drawing after reopen",
          apply(s, ops + [inside, dict(push, distance=5)]) and abs(volume(s) - 201500) < 1e-6, s.status())
    s.close()

s = Session(None)
copy_circle = dict(id="profile", type="circle", plane=face("copyboard", (150, 30, 20)), radius=10)
check("Cutting a moved circle on a linked copy changes both linked instances",
      apply(s, coplanar + [copy_circle, inside]) and owner(s) == "copyboard"
      and apply(s, coplanar + [copy_circle, inside, push]) and abs(volume(s) - 198429.2036732051) < 1e-6
      and abs(volume(s) - volume(s, "copyboard")) < 1e-6, s.status())

normal = [0, 0.6, 0.8]
tilted = [dict(base[0], plane=dict(origin=[0, 0, 0], normal=normal), x=[1, 0, 0]), base[1]]
polygon = dict(id="profile", type="polygon", plane=face(point=(25, 36, -2), normal=normal), radius=5, sides=4)
along = move((8, 8, -6))
check("A diagonal in-plane move on a rotated face retains the polygon and allows a cut",
      apply(s, tilted + [polygon, along]) and owner(s) == "board"
      and apply(s, tilted + [polygon, along, push]) and abs(volume(s) - 199750) < 1e-6, s.status())

hole = [
    dict(rect, id="hole", plane=face(point=(45, 40, 20)), size=[10, 20]),
    dict(push, id="hole_cut", target=dict(rect="hole"), distance=-20),
]
cover = dict(rect, plane=face(point=(10, 35, 20)), size=[30, 30])
check("A filled profile over a hole detaches even though its outline still lies on the face",
      apply(s, base + hole + [cover, move((25, 0, 0))]) and owner(s) == "", s.status())
line = dict(id="profile", type="line", plane=face(point=(10, 10, 20)), end=[90, 10, 20])
check("A line crossing a hole detaches even though both endpoints remain on the face",
      apply(s, base + hole + [line, move((0, 40, 0))]) and owner(s) == "", s.status())
check("A line along the face stays attached",
      apply(s, base + hole + [line, move((0, 20, 0))]) and owner(s) == "board", s.status())
slot = [dict(hole[0], plane=face(point=(45, 0, 20)), size=[10, 100]), hole[1]]
check("Moving onto a disconnected coplanar face of the same board detaches",
      apply(s, base + slot + [rect, move((65, 0, 0))]) and owner(s) == "", s.status())
arc = dict(id="profile", type="arc", plane=face(point=(20, 20, 20)), mid=[50, 40, 20], end=[80, 20, 20])
check("An arc with its endpoints inside but its curve beyond the edge detaches",
      apply(s, base + [arc, move((0, 65, 0))]) and owner(s) == "", s.status())
check("An arc wholly inside the face stays attached",
      apply(s, base + [arc, move((0, 50, 0))]) and owner(s) == "board", s.status())
s.close()

sys.exit(checks.done())

"""H836 (T600): every action on every awkward model. Each action worked and each model worked; the two together
didn't (H833, H834, H837, H838). So each action (one or more recipes per op type, made from the board it acts on)
is crossed with each awkward model (a plain board, one made beside a Cut, Fuse, Body and Link somebody made in
FreeCAD, the mirrored side of a pair, a copy of a row that isn't the first, a rail trimmed across a row, a board
from a drawing moved and turned first, a board in a group inside a group), and these rules must hold every time:
  - it works, or refuses with a sentence for William: never a Python error;
  - nothing it didn't name has moved or changed (context.invariants), the hand-made objects included;
  - undo brings back exactly what was there, and doing it again gives the same;
  - saved and opened, and built afresh from its actions, it is the same model;
  - a drawing a cut or pull used is gone, on the mirrored side as on the original; no empty slot where a board stands.
FreeCAD's changes are crossed too: each kind of feature FreeCAD can add (test_freecad_edits.EDITS), on a cabinet,
one whose journal already has a FreeCAD floor and one with a Plans page, through a reload and through a merge, must
give FreeCAD's own solid or be refused in words naming only what that save changed; the file must hold what the
reload shows; and through a real worker, as the window asks (a save, then the reload), it must answer.

A new op type with no recipe fails here, saying what to add. A recipe refused on the plain board tests nothing and
fails too. Which crossings run: every one with CROSSING_ALL=1 (the night run's GATE_FULL=1 counts), else the actions
whose handler's file changed since the change's base (tools/test_scope.py), first, then the rest, until
CROSSING_BUDGET_S (default 60) is spent; CROSSING_ONLY=<model>:<recipe>,... picks crossings by name (wildcards: `*:*(merge)`).

  freecadcmd worker/test_actions_on_awkward_models.py        (TESTDIR=<folder> for its files)"""
from contextlib import closing
import inspect
import os
import re
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import FreeCAD as App
from common import OpError
from model import Model
from op_contracts import collect_contracts
from project_files import _same_solid
from quantity import UnitMismatch
from scenario.context import SolidValidity, diff, invariants, named_boards, reopened_snapshot, snap
from session import Session
from fnmatch import fnmatch
import importlib
import test_freecad_edits as fc

R = [0, 0]
T0 = time.perf_counter()


def check(name, cond, detail=""):
    R[0 if cond else 1] += 1
    if not cond:
        print(f"\nFAIL {name}  {str(detail)[:1500]}", flush=True)


tmp = os.environ.get("TESTDIR")
if tmp is None:
    scratch = Path(HERE).parent / "scratch"
    scratch.mkdir(exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="napkin-crossing-", dir=scratch)
    (Path(tmp) / ".metadata_never_index").touch()
os.makedirs(tmp, exist_ok=True)

# ---------------- never a Python error ----------------
PY_ERRORS = {}
_apply = Model.apply


def _apply_watched(self, op):
    try:
        return _apply(self, op)
    except Exception as e:
        if not (isinstance(e, (OpError, UnitMismatch)) or getattr(e, "plain", False)):
            PY_ERRORS[op.get("id")] = traceback.format_exc(limit=4)
        raise


Model.apply = _apply_watched

# ---------------- the awkward models ----------------
Z = [0, 0, 1]


def box(bid, x, y, z=0, w=100, d=50, h=20):
    return [dict(id=f"r_{bid}", type="rect", plane=dict(normal=Z, origin=[x, y, z]), size=[w, d]),
            dict(id=f"n_{bid}", type="new_board", target=dict(rect=f"r_{bid}"), distance=h, body=bid)]


FAR = box("far", 3000, 3000)          # a bystander in every model: nothing ever names it


def plain():
    return box("a", 0, 0) + FAR, "a", {"a"}


def made_in_freecad():
    return box("a", 0, 0) + box("d", 300, 0) + FAR, "a", {"a"}


def mirrored_pair():
    return (box("a", 0, 0) + [dict(id="m", type="mirror", targets=["a"], new_ids=["b"], group="g",
                                   plane=dict(point=[0, 100, 0], normal=[0, 1, 0]))] + FAR, "b", {"a", "b"})


def row():
    return (box("r0", 0, 0) + [dict(id="row", type="move", targets=["r0"], vector=[150, 0, 0], copy=True, count=2,
                                    new_ids=["r1", "r2"])] + FAR, "r1", {"r0", "r1", "r2"})


def trimmed_row():
    rails = ["r0", "r1", "r2"]
    return (box("r0", 40, 60, 10, 200, 40, 20)
            + [dict(id="row", type="move", targets=["r0"], vector=[0, 180, 0], copy=True, count=2, new_ids=rails[1:])]
            + box("stile", 0, 0, 0, 60, 1000, 14)
            + [dict(id="trim", type="solid", kind="trim", targets=["stile", *rails], follow=True)] + FAR,
            "r1", {*rails, "stile"})


def turned_drawing():
    return ([dict(id="r_t", type="rect", plane=dict(normal=Z, origin=[0, 0, 0]), size=[100, 50]),
             dict(id="mv_t", type="move", targets=["r_t"], vector=[40, 30, 0]),
             dict(id="rt_t", type="rotate", targets=["r_t"], centre=[40, 30, 0], axis=Z, angle=30),
             dict(id="n_t", type="new_board", target=dict(rect="r_t"), distance=20, body="t")] + FAR, "t", {"t"})


def group_in_group():
    return (box("g1", 0, 0) + box("g2", 0, 200) + box("g3", 300, 0)
            + [dict(id="ga", type="make_assembly", targets=["g1", "g2"], new_id="inner"),
               dict(id="gb", type="make_assembly", targets=["g1", "g2", "g3"], new_id="outer")] + FAR,
            "g1", {"g1", "g2", "g3"})


def sphere_model():
    return [dict(id="rv_a", type="revolve", kind="sphere", center=[0, 0, 25], diameter=50.0, body="a")] + FAR, "a", {"a"}


def turned_leg():
    """H847: half an outline spun round its centre line, and a cove cut round it."""
    front = [0, -1, 0]
    return ([dict(id="r_l", type="rect", plane=dict(normal=front, origin=[0, 0, 0]), size=[25, 120]),
             dict(id="rv_l", type="revolve", kind="profile", body="a", axis=dict(point=[0, 0, 0], direction=Z),
                  profile=dict(drawing=["r_l"], normal=front, areas=[[10, 0, 50]])),
             dict(id="c_l", type="circle", plane=dict(normal=front, origin=[25, 0, 60]), radius=6),
             dict(id="rv_c", type="revolve", kind="profile", cut=True, into="a", axis=dict(point=[0, 0, 0], direction=Z),
                  profile=dict(drawing=["c_l"], normal=front, areas=[[25, 0, 60]]))] + FAR, "a", {"a"})


MODELS = {"plain": plain, "made in FreeCAD": made_in_freecad, "mirrored side": mirrored_pair,
          "second copy of a row": row, "trimmed across a row": trimmed_row, "moved and turned drawing": turned_drawing,
          "group in a group": group_in_group, "sphere": sphere_model, "turned leg": turned_leg}


# ---------------- where an action goes: read from the board's own solid ----------------
class Site:
    """The board an action acts on, read from its solid: its top face, a long top edge, the front face, a partner
    board's place. Recipes name points through it, so they act on whatever shape and place the model gave it."""

    def __init__(self, sess, bid):
        m = sess.model
        self.bid, self.sess = bid, sess
        shape = m.world_shape(m.body(bid))
        self.box = shape.BoundBox
        tops = [f for f in shape.Faces if f.Surface.__class__.__name__ == "Plane"
                and f.normalAt(0, 0).getAngle(App.Vector(*Z)) < 1e-6
                and any(e.Curve.__class__.__name__ == "Line" for e in f.Edges)]      # not a turned leg's round end
        if not tops:
            bb = self.box
            self.z = bb.ZMax
            self.a = App.Vector(bb.XMin, bb.YMin, bb.ZMax)
            self.b = App.Vector(bb.XMax, bb.YMin, bb.ZMax)
            self.u, self.v, self.n = App.Vector(1, 0, 0), App.Vector(0, 1, 0), App.Vector(*Z)
            self.length = max(bb.XLength, 1.0)
            self.depth = max(bb.YLength, 1.0)
            self.top = shape.Faces[0] if shape.Faces else None
            return
        top = max(tops, key=lambda f: (round(f.BoundBox.ZMax, 3), f.Area))
        self.z = top.BoundBox.ZMax
        lines = [e for e in top.Edges if e.Curve.__class__.__name__ == "Line"]
        edge = max(lines, key=lambda e: e.Length)
        a, b = (v.Point for v in edge.Vertexes)
        self.a, self.b = a, b
        c = top.CenterOfMass
        u = (b - a).normalize()
        mid = (a + b) * 0.5
        v = c - mid
        v = (v - u * v.dot(u)).normalize()
        self.u, self.v, self.n = u, v, App.Vector(*Z)
        self.length = edge.Length
        self.depth = max((p.Point - mid).dot(v) for p in top.Vertexes)
        self.top = top

    def at(self, s, t, up=0.0):
        """A point on the top: s along the long edge (0..1), t mm in from it, up mm above."""
        p = self.a + self.u * (self.length * s) + self.v * t + self.n * up
        return [round(p.x, 6), round(p.y, 6), round(p.z, 6)]

    def face(self, s=0.5, t=None):
        return dict(body=self.bid, normal=Z, point=self.at(s, self.depth / 2 if t is None else t))

    def edge(self):
        return dict(body=self.bid, a=self.at(0, 0), b=self.at(1, 0))

    def front(self):
        n = self.v * -1
        p = self.a + self.u * (self.length / 2) + self.n * -1.0
        return dict(body=self.bid, normal=[round(n.x, 9), round(n.y, 9), round(n.z, 9)], point=[p.x, p.y, p.z])

    def plane_on(self, s=0.5, t=None):
        return dict(on=self.face(s, t))

    def beside(self, gap=60):
        """A place on the ground past the board's far end, along its long edge."""
        p = self.a + self.u * (self.length + gap)
        return [round(p.x, 6), round(p.y, 6), 0.0]

    def object_name(self):
        return self.sess.model.body(self.bid).Name


def _r9(v):
    return [round(v.x, 9), round(v.y, 9), round(v.z, 9)]


def rect_on(rid, site, size=(10, 10), s=0.5, t=None):
    return dict(id=rid, type="rect", plane=site.plane_on(s, t), size=list(size))


def square_lines(site, prefix):
    """Four lines closing a square on the top, and the region push that uses them (H834)."""
    pts = [site.at(0.4, 10), site.at(0.6, 10), site.at(0.6, 30), site.at(0.4, 30)]
    lines = [dict(id=f"{prefix}{i}", type="line", plane=dict(on=dict(body=site.bid, normal=Z, point=pts[i])),
                  end=pts[(i + 1) % 4]) for i in range(4)]
    return pts, lines, [line["id"] for line in lines]


def ground_board(bid, at, w=40, d=40, h=20):
    return [dict(id=f"r_{bid}", type="rect", plane=dict(normal=Z, origin=at), size=[w, d]),
            dict(id=f"n_{bid}", type="new_board", target=dict(rect=f"r_{bid}"), distance=h, body=bid)]


def overlapping_piece(site, bid):
    """A separate board half sunk into the top: a partner for solids."""
    rid = f"r_{bid}"
    return [dict(id=rid, type="rect", plane=dict(origin=site.at(0.4, site.depth / 3, -5), normal=Z), size=[20, 20]),
            dict(id=f"n_{bid}", type="new_board", target=dict(rect=rid), distance=10, body=bid)]


def _region_push(site, dist, outside=False):
    pts, lines, ids = square_lines(site, "ln")
    return lines + [dict(id="x", type="push_pull", distance=dist, outside=outside,
                         target=dict(face=dict(body=site.bid, normal=Z, point=site.at(0.5, 20)),
                                     region=dict(normal=Z, outline=pts, lines=ids)))]


def _redrawn(site):
    """The drawing the board starts from, changed (H864): a spun one's centre line 5 mm further from it, a pulled one's
    far side 5 mm out. A ball has none: a made-up one, which is refused."""
    from edit_drawing import drawing_at
    d = drawing_at(site.sess.model, site.bid)["drawing"]
    if d is None:
        step = drawing_at(site.sess.model, site.bid)["step"]
        d = dict(object=step["object"] if step else "None", plane=dict(origin=[0, 0, 0], x=[1, 0, 0], y=[0, 1, 0]),
                 geometry=[dict(kind="circle", centre=[0, 30], radius=5)])
    lines, op = [dict(g) for g in d["geometry"]], dict(id="x", type="edit_drawing", body=site.bid, object=d["object"], plane=d["plane"])
    points = [(g, k) for g in lines for k in ("a", "mid", "b", "centre") if k in g]
    if "spin" in d:
        op["axis"] = -5.0 if sum(g[k][1] for g, k in points) > 0 else 5.0
    else:
        far = max(g[k][0] for g, k in points)
        for g, k in points:
            if g[k][0] > far - 1e-4:
                g[k] = [g[k][0] + 5, g[k][1]]
    return [dict(op, geometry=lines)]


def _dimple(site, **more):
    """A round hollow in the top: a circle standing on it, spun round the upright through its centre."""
    c, n = App.Vector(*site.at(0.5, site.depth / 2)), site.v
    return [dict(id="x_c", type="circle", plane=dict(origin=list(c), normal=_r9(n)), radius=4),
            dict(dict(id="x", type="revolve", kind="profile", cut=True, into=site.bid, axis=dict(point=list(c), direction=Z),
                      profile=dict(drawing=["x_c"], normal=_r9(n), areas=[list(c + site.u * 2)])), **more)]


def _row_of_site(site):
    return dict(id="x_row", type="move", targets=[site.bid], vector=[0, 0, 300], copy=True, count=2,
                new_ids=["x_c1", "x_c2"])


def _fit(site):
    tgt = ground_board("x_tgt", site.beside(), 40, 40, 40)
    return tgt + [dict(id="x", type="fit", body=site.bid, target_body="x_tgt", axis=0, fit_mode=0,
                       face=dict(normal=[round(-c, 9) for c in site.u], point=site.beside()))]


def _untie(site):
    """A board drawn on the ground between the site's far end and another board, tied to both (H699), then untied."""
    u = [round(c, 9) for c in site.u]
    return ground_board("x_p", site.beside(60)) + [
        dict(id="x_r", type="rect", plane=dict(origin=site.beside(0), normal=Z, xdir=u), size=[60, 20]),
        dict(id="x_n", type="new_board", target=dict(rect="x_r"), distance=20, body="x_b", ties=dict(between_faces=True)),
        dict(id="x", type="untie", body="x_b")]


def _step_deleted(site):
    """The board's last step deleted (H867); one with no steps of its own is refused."""
    from feature_stack import board_shape_chain
    ref = site.sess.model.board(site.sess.model.body(site.bid))
    chain = board_shape_chain(ref.definition) if ref.shown.steps_back else []
    return [dict(id="x", type="delete_step", body=site.bid, object=chain[-1].Name if chain else "None")]


# (op type, recipe name, ops made from the site). The last op is the action; any before it are what it acts on.
RECIPES = [
    ("rect", "rect", lambda s: [rect_on("x", s)]),
    ("circle", "circle", lambda s: [dict(id="x", type="circle", plane=s.plane_on(), radius=5)]),
    ("polygon", "polygon", lambda s: [dict(id="x", type="polygon", plane=s.plane_on(), radius=5, sides=6)]),
    ("line", "line", lambda s: [dict(id="x", type="line", plane=s.plane_on(0.3), end=s.at(0.6, s.depth / 2))]),
    ("arc", "arc", lambda s: [dict(id="x", type="arc", plane=s.plane_on(0.3), mid=s.at(0.45, s.depth / 2 + 4),
                                   end=s.at(0.6, s.depth / 2))]),
    ("curve", "curve", lambda s: [dict(id="x", type="curve", plane=s.plane_on(0.3),
                                       poles=[s.at(0.3, 10), s.at(0.4, 20), s.at(0.5, 20), s.at(0.6, 10)])]),
    ("revolve", "revolve sphere", lambda s: [dict(id="x", type="revolve", kind="sphere", center=[300, 300, 25],
                                                  diameter=50.0, body="x_sph")]),
    ("revolve", "revolve a drawing", lambda s: [
        dict(id="x_r", type="rect", plane=dict(origin=[300, 300, 0], normal=Z), size=[20, 30]),
        dict(id="x", type="revolve", kind="profile", body="x_rv", axis=dict(point=[300, 300, 0], direction=[0, 1, 0]),
             profile=dict(drawing=["x_r"], normal=Z, areas=[[310, 310, 0]]))]),
    ("edit_drawing", "edit the outline", _redrawn),
    ("change_edges", "add the far edge to a rounding", lambda s: [
        dict(id="x_f", type="fillet", targets=[s.edge()], radius=2),
        dict(id="x", type="change_edges", body=s.bid, object="Fillet", of=["x_f"],
             targets=[s.edge(), dict(body=s.bid, a=s.at(0, s.depth), b=s.at(1, s.depth))])]),
    ("delete_step", "delete the last step", _step_deleted),
    ("delete_step", "delete a cut under a rounding", lambda s: [
        rect_on("x_r", s), dict(id="x_c", type="push_pull", target=dict(rect="x_r"), distance=-5),
        dict(id="x_f", type="fillet", targets=[s.edge()], radius=2),
        dict(id="x", type="delete_step", body=s.bid, object="None", of=["x_c"])]),
    ("revolve", "revolve cut into the top", lambda s: _dimple(s)),
    ("revolve", "revolve cut into the top from outside", lambda s: _dimple(s, outside=True)),
    ("guide", "guide", lambda s: [dict(id="x", type="guide", point=s.at(0, 0), direction=Z)]),
    ("delete_guides", "delete_guides", lambda s: [dict(id="x_g", type="guide", point=s.at(0, 0)),
                                                  dict(id="x", type="delete_guides")]),
    ("push_pull", "cut a drawing", lambda s: [rect_on("x_r", s), dict(id="x", type="push_pull", target=dict(rect="x_r"),
                                                                     distance=-5)]),
    ("push_pull", "cut a drawing from outside", lambda s: [rect_on("x_r", s), dict(
        id="x", type="push_pull", target=dict(rect="x_r"), distance=-5, outside=True)]),
    ("push_pull", "cut through", lambda s: [dict(id="x_c", type="circle", plane=s.plane_on(), radius=4), dict(
        id="x", type="push_pull", target=dict(rect="x_c"), distance=-100, through=True)]),
    ("push_pull", "pull the top", lambda s: [dict(id="x", type="push_pull", target=dict(face=s.face()), distance=5)]),
    ("push_pull", "cut drawn lines", lambda s: _region_push(s, -5)),
    ("push_pull", "pull drawn lines", lambda s: _region_push(s, 5)),
    ("push_pull", "cut drawn lines from outside", lambda s: _region_push(s, -5, True)),
    ("new_board", "pull a piece off the top", lambda s: [rect_on("x_r", s), dict(
        id="x", type="new_board", target=dict(rect="x_r"), distance=10, body="x_b")]),
    ("resize_stock", "resize_stock", lambda s: [dict(id="x", type="resize_stock", target=dict(face=s.front()),
                                                     distance=5)]),
    ("fillet", "fillet", lambda s: [dict(id="x", type="fillet", targets=[s.edge()], radius=2)]),
    ("chamfer", "chamfer", lambda s: [dict(id="x", type="chamfer", targets=[s.edge()], size=2)]),
    ("profile_cut", "profile_cut", lambda s: [dict(id="x", type="profile_cut", face=s.face(), targets=[s.edge()],
                                                   profile=dict(name="cove"), size=4)]),
    ("profile_add", "profile_add", lambda s: [
        rect_on("x_w", s, (s.length * 0.8, 10), 0.1, s.depth - 10),
        dict(id="x_wp", type="push_pull", target=dict(rect="x_w"), distance=20),
        dict(id="x", type="profile_add", face=s.face(0.5, 10), profile=dict(name="cove"), size=4,
             targets=[dict(body=s.bid, a=s.at(0.1, s.depth - 10), b=s.at(0.9, s.depth - 10))])]),
    ("hole", "hole", lambda s: [dict(id="x", type="hole", face=s.face(0.3), center=s.face(0.3)["point"],
                                     diameter=5)]),
    ("move", "move", lambda s: [dict(id="x", type="move", targets=[s.bid], vector=[0, 0, 40])]),
    ("move", "copy", lambda s: [dict(id="x", type="move", targets=[s.bid], vector=[0, 0, 40], copy=True, count=1,
                                     new_ids=["x_c"])]),
    ("move", "copy inside its row", lambda s: [dict(id="x", type="move", targets=[s.bid], vector=[0, 0, 40],
                                                    copy=True, count=1, detach=True, new_ids=["x_c"])]),
    ("move", "copy with a group id missing", lambda s: [dict(id="x", type="move", targets=[s.bid], vector=[0, 0, 40],
                                                             copy=True, count=2, detach=True, new_ids=["x_c1", "x_c2"],
                                                             groups={"nogroup": ["x_g1"]})]),
    ("rotate", "rotate", lambda s: [dict(id="x", type="rotate", targets=[s.bid], centre=s.at(0, 0), axis=Z, angle=15)]),
    ("scale", "stretch along its length", lambda s: [dict(id="x", type="scale", targets=[s.bid], anchor=s.at(0, 0),
                                                           factors=[1.5, 1, 1], axes=[_r9(s.u), _r9(s.v), _r9(s.n)])]),
    ("scale", "scale evenly", lambda s: [dict(id="x", type="scale", targets=[s.bid], anchor=s.at(0, 0), factors=[1.2] * 3)]),
    ("mirror", "mirror", lambda s: [dict(id="x", type="mirror", targets=[s.bid], new_ids=["x_m"], group="x_g",
                                         plane=dict(point=s.beside(10), normal=[round(c, 9) for c in s.u]))]),
    ("delete", "delete", lambda s: [dict(id="x", type="delete", targets=[s.bid])]),
    ("hide", "hide", lambda s: [dict(id="x", type="hide", targets=[s.bid])]),
    ("set_material", "set_material", lambda s: [dict(id="x", type="set_material", targets=[s.bid],
                                                     material="white-oak")]),
    ("turn_grain", "turn_grain", lambda s: [dict(id="x", type="turn_grain", targets=[s.bid])]),
    ("rename", "rename", lambda s: [dict(id="x", type="rename", kind="board", object_id=s.bid, label="Renamed")]),
    ("detach", "detach", lambda s: [dict(id="x", type="detach", targets=[s.bid])]),
    ("make_unique", "make_unique", lambda s: [dict(id="x", type="make_unique", targets=[s.bid])]),
    ("make_assembly", "make_assembly", lambda s: ground_board("x_p", s.beside()) + [
        dict(id="x", type="make_assembly", targets=[s.bid, "x_p"], new_id="x_a")]),
    ("ungroup", "ungroup", lambda s: ground_board("x_p", s.beside()) + [
        dict(id="x_a", type="make_assembly", targets=[s.bid, "x_p"], new_id="x_asm"),
        dict(id="x", type="ungroup", targets=[s.bid])]),
    ("ungroup", "ungroup a whole group", lambda s: ground_board("x_p", s.beside()) + [
        dict(id="x_a", type="make_assembly", targets=[s.bid, "x_p"], new_id="x_asm"),
        dict(id="x", type="ungroup", targets=[s.bid, "x_p"], apart=["x_asm"])]),
    ("make_component", "make_component", lambda s: [dict(id="x", type="make_component", body=s.bid, name="Part")]),
    ("solid", "union", lambda s: overlapping_piece(s, "x_p") + [dict(id="x", type="solid", kind="union",
                                                                     targets=[s.bid, "x_p"])]),
    ("solid", "subtract", lambda s: overlapping_piece(s, "x_p") + [dict(id="x", type="solid", kind="subtract",
                                                                        targets=[s.bid, "x_p"])]),
    ("solid", "intersect", lambda s: overlapping_piece(s, "x_p") + [dict(id="x", type="solid", kind="intersect",
                                                                         targets=[s.bid, "x_p"])]),
    ("solid", "trim", lambda s: overlapping_piece(s, "x_p") + [dict(id="x", type="solid", kind="trim",
                                                                    targets=["x_p", s.bid], cutters=1)]),
    ("fit", "fit", _fit),
    ("unfit", "unfit", lambda s: _fit(s)[:-1] + [dict(_fit(s)[-1], id="x_f"),
                                                 dict(id="x", type="unfit", body=s.bid, axis=0, value="150mm")]),
    ("untie", "untie", _untie),
    ("array_number", "array_number", lambda s: [_row_of_site(s), dict(id="x", type="array_number", body=s.bid,
                                                                       row="x_row", number=4, new_ids=["x_c3"])]),
    ("array_spacing", "array_spacing", lambda s: [_row_of_site(s), dict(id="x", type="array_spacing", body=s.bid,
                                                                        row="x_row", vector=[0, 0, 250])]),
    ("set_board_tip", "set_board_tip", lambda s: [dict(id="x", type="set_board_tip", body=s.bid, step=1)]),
    ("board_apply_step", "board_apply_step", lambda s: [
        rect_on("x_r", s), dict(id="x_pp", type="push_pull", target=dict(rect="x_r"), distance=-5),
        dict(id="x_st", type="set_board_tip", body=s.bid, step=1),
        dict(id="x", type="board_apply_step", body=s.bid, at=1, step=2,
             ops=[rect_on("x_r", s), dict(id="x_pp", type="push_pull", target=dict(rect="x_r"), distance=-5)])]),
    ("bake", "bake", lambda s: [dict(id="x_f", type="fillet", targets=[s.edge()], radius=2),
                                dict(id="x", type="bake", body=s.bid, of="x_f")]),
    ("property_edit", "property_edit", lambda s: [dict(id="x", type="property_edit", body=s.bid,
                                                       object=s.object_name(), property="Label", value="Edited",
                                                       mode="value")]),
    ("loft", "loft", lambda s: [rect_on("x_r1", s, (20, 20)),
                                dict(id="x_r2", type="rect", size=[10, 10],
                                     plane=dict(origin=s.at(0.5, s.depth / 2, 40), normal=Z)),
                                dict(id="x", type="loft", sections=[dict(rect="x_r1"), dict(rect="x_r2")], body="x_b")]),
    ("sweep", "sweep", lambda s: [rect_on("x_r", s, (10, 10)),
                                  dict(id="x_l", type="line", plane=dict(origin=s.at(0.5, s.depth / 2),
                                                                         normal=[round(c, 9) for c in s.u]),
                                       end=s.at(0.5, s.depth / 2, 50)),
                                  dict(id="x", type="sweep", profile=dict(rect="x_r"), path=["x_l"], body="x_b")]),
]
# What William would read as a Python error: an exception's name in front of the sentence.
PYTHON_ERROR = re.compile(r"^[A-Z][A-Za-z]*(Error|Exception): ")
# Found by this test and written down for the integrator, not fixed here (H836): a crossing listed here must still fail.
KNOWN = {}
# Refused everywhere, on purpose: a damaged or hand-edited journal (H834 item 4). Must say why on every model.
MUST_REFUSE = {"copy with a group id missing"}


# ---------------- what is compared ----------------
def drawings(sess):
    """Drawn lines left in the model, by their action's ID, with where they are."""
    out = {}
    for o in sess.doc.Objects:
        lid = getattr(o, "SSLineId", "")
        if lid and hasattr(o, "Shape") and not o.Shape.isNull():
            bb = o.Shape.BoundBox
            out[lid] = tuple(round(v, 3) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax))
    return out


def hand_made(sess, names):
    out = {}
    for n in names:
        o = sess.doc.getObject(n)
        if o is None:
            out[n] = None
            continue
        bb = o.Shape.BoundBox
        out[n] = (round(o.Shape.Volume, 2), tuple(round(v, 3) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)))
    return out


def state(sess, names=()):
    return {"snap": snap(sess), "drawings": drawings(sess), "hand": hand_made(sess, names), "slots": false_slots(sess)}


def false_slots(sess):
    """Dashed empty slots drawn where a board stands: the row's first board moved by the slot's offset lands on one."""
    m = sess.model
    bodies = m.bodies()
    boxes = {bid: m.world_shape(o).BoundBox for bid, o in bodies.items()}
    out = []
    for source, offsets in m.empty_row_slots().items():
        src = boxes.get(source)
        if src is None:
            continue
        for off in offsets:
            ghost = App.BoundBox(src)
            ghost.move(App.Vector(*off))
            for bid, bb in boxes.items():
                if all(abs(a - b) < 0.01 for a, b in zip(
                        (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax),
                        (ghost.XMin, ghost.YMin, ghost.ZMin, ghost.XMax, ghost.YMax, ghost.ZMax))):
                    out.append((source, off, bid))
    return out


def state_difference(a, b):
    out = {}
    if a["snap"] != b["snap"]:
        out["boards"] = diff(a["snap"], b["snap"])
        if a["snap"]["groups"] != b["snap"]["groups"]:
            out["groups"] = (a["snap"]["groups"], b["snap"]["groups"])
    for key in ("drawings", "hand", "slots"):
        if a[key] != b[key]:
            out[key] = (a[key], b[key])
    return out


def used_lines(ops):
    """Drawn lines a cut or pull used: its region's lines, or the line loop it pushed."""
    by_id = {op["id"]: op for op in ops}
    out = set()
    for op in ops:
        if op["type"] not in ("push_pull", "new_board"):
            continue
        target = op.get("target", {})
        out.update(target.get("region", {}).get("lines", ()))
        if by_id.get(target.get("rect"), {}).get("type") == "line":
            out.add(target["rect"])
    return out


# ---------------- one model, every action ----------------
class Crossing:
    def __init__(self, name, build):
        self.name = name
        self.base, self.site_id, self.family = build()
        self.names = ()
        self.floored = False
        path = os.path.join(tmp, name.replace(" ", "-"), "model.FCStd")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if name == "made in FreeCAD":                          # H834: objects with no Napkin properties at all
            with closing(Session(path, fresh=True)) as s:
                s.sync(self.base)
                s.save()
            doc = App.openDocument(path)
            try:
                self.names = add_hand_made_objects(doc)
                doc.save()
            finally:
                App.closeDocument(doc.Name)
            self.s = Session(path)
            self.base = [e["op"] for e in self.s.applied]
            self.floored = True
        else:
            self.s = Session(path, fresh=True)
            self.s.sync(self.base)
        bad = [(e["id"], e.get("message")) for e in self.s.status() if e["status"] != "ok"]
        check(f"{name}: the model builds", not bad, bad)
        self.validity = SolidValidity(False)
        self.state0 = state(self.s, self.names)

    def run(self, op_type, recipe, make):
        s, label = self.s, f"{self.name} x {recipe}"
        PY_ERRORS.clear()
        try:
            ops = make(Site(s, self.site_id))
        except Exception:
            check(f"{label}: the recipe finds its place on the board", False, traceback.format_exc(limit=3))
            return None
        target = self.base + ops
        before_ops = [e["op"] for e in s.applied]
        before = snap(s)
        s.sync(target)
        status = s.status()
        mine = status[len(self.base):]
        said = [e.get("message", "") for e in mine if e["status"] != "ok"]
        python = PY_ERRORS or [m for m in said if PYTHON_ERROR.match(m)]
        if (self.name, recipe) in KNOWN:
            print(f"crossing: known ({KNOWN[(self.name, recipe)]}): {label}: {python and said}", flush=True)
            check(f"{label}: still a known failure ({KNOWN[(self.name, recipe)]}); fixed? take it off KNOWN", python)
        else:
            check(f"{label}: never a Python error", not python, PY_ERRORS or said)
        refused = [e for e in mine if e["status"] != "ok"]
        check(f"{label}: works, or says why", all(isinstance(e.get("message"), str) and e["message"].strip()
                                                  for e in refused), refused)
        accepted = not refused
        facts = {}
        after = snap(s, facts=facts)
        allowed = named_boards(before_ops, target) | self.family
        for name, ok, detail in invariants(s, target, status, before, after, facts, allowed, self.validity):
            check(f"{label}: {name}", ok, detail)
        live = state(s, self.names)
        check(f"{label}: the hand-made objects are as they were", live["hand"] == self.state0["hand"],
              (self.state0["hand"], live["hand"]))
        check(f"{label}: no empty slot where a board stands", not live["slots"], live["slots"])
        if accepted:
            left = sorted(set(used_lines(ops)) & set(live["drawings"]))
            check(f"{label}: the drawing it used is gone", not left, left)
        s.sync(self.base)
        back = state(s, self.names)
        check(f"{label}: undo brings back exactly what was there", back == self.state0, state_difference(self.state0, back))
        s.sync(target)
        again = state(s, self.names)
        check(f"{label}: doing it again gives the same", again == live, state_difference(live, again))
        if accepted:
            self.deep(label, target, live["snap"])
        s.sync(self.base)
        return mine[-1]

    def deep(self, label, ops, live):
        try:
            reopened, _ = reopened_snapshot(self.s, tmp)
            check(f"{label}: saved and opened, the same model", reopened == live, diff(live, reopened))
        except Exception:
            check(f"{label}: saved and opened, the same model", False, traceback.format_exc(limit=3))
        if self.floored:                    # FreeCAD's hand-made objects aren't in the actions: no fresh build
            return
        fresh = Session(None)
        try:
            fresh.sync(ops)
            rebuilt = snap(fresh)
            check(f"{label}: built afresh from its actions, the same model", rebuilt == live, diff(live, rebuilt))
        except Exception:
            check(f"{label}: built afresh from its actions, the same model", False, traceback.format_exc(limit=3))
        finally:
            fresh.close()
            App.setActiveDocument(self.s.doc.Name)


def add_hand_made_objects(doc):
    return importlib.import_module("scenario.99_cut_from_freecad")._add_hand_made_objects(doc)


# ---------------- FreeCAD's changes, on models Napkin changed too ----------------
TIES = dict(between_faces=True, corner=True, drawn_on_face=True, trim_follows_cutter=True, copies_tie=True,
            move_unties=True, property_edit_unties=True, move_snap_ties=True)


def tied_pair():
    """A board 'mv' tied to 'tg' by Napkin's own ties, which FreeCAD doesn't follow by itself (I133, H837)."""
    def board(bid, x, w):
        return [dict(id=f"r_{bid}", type="rect", plane=dict(origin=[x, 2000, 0], normal=Z), size=[w, 100]),
                dict(id=f"n_{bid}", type="new_board", target=dict(rect=f"r_{bid}"), distance=40, body=bid,
                     ties=dict(TIES))]
    return board("tg", 0, 100) + board("mv", 400, 200) + [
        dict(id="m_mv", type="move", targets=["mv"], vector=[-300, 0, 0], ties=dict(TIES))]


def move_tied_beside_thickness(doc):
    """FreeCAD moves the board another is tied to, and adds a Thickness, which keeps the save whole (H837 item 2)."""
    tg = fc.body_of(doc, "tg")
    tg.Placement = App.Placement(tg.Placement.Base + App.Vector(50, 0, 0), tg.Placement.Rotation)
    fc.thickness(doc)


FREECAD_EDITS = [(name, fn) for name, fn, _ in fc.EDITS] + [
    ("thickness", fc.thickness), ("pad length beside a thickness", fc.mixed), ("pointed hole", fc.pointed_hole),
    ("tied board's partner moved beside a thickness", move_tied_beside_thickness)]
CABINETS = {"cabinet": (), "cabinet over an earlier FreeCAD save": ("floor",), "cabinet with a Plans page": ("plans",)}
NAPKIN_MOVE = dict(id="m_far", type="move", targets=["far"], vector=[0, 0, 50])


def _napkin_cabinet(path, kind):
    """The cabinet, a tied pair and a bystander, saved; with an earlier FreeCAD save kept whole, or a Plans page."""
    s = Session(path, fresh=True)
    s.sync(fc.cabinet() + tied_pair() + FAR)
    if "plans" in kind:
        s.prepare_plans()
    s.save()
    if "floor" in kind:
        def far_thickness(doc):
            b = fc.body_of(doc, "far")
            name, _ = fc.face_named(b.Tip, (0, 0, 1))
            th = b.newObject("PartDesign::Thickness", "Thickness")
            th.Base = (b.Tip, [name])
            th.Value = 4
        fc.edit_in_freecad(path, far_thickness)
        s.reload_outside()
        s.save()
    return s


def _added_by(base_path, path):
    """Type and label of every object FreeCAD's save has that the version it opened hadn't."""
    def names(p):
        doc = App.openDocument(p, True)
        try:
            return {o.Name: (o.TypeId.split("::")[-1], o.Label) for o in doc.Objects}
        finally:
            App.closeDocument(doc.Name)
    before, after = names(base_path), names(path)
    return {w for n, words in after.items() if n not in before for w in words}


def _solids_differ(s, shapes, skip=()):
    mine = {bid: s.model.board(o).world_shape() for bid, o in s.model.bodies().items()}
    return sorted(b for b in shapes if b not in skip and (b not in mine or not _same_solid(mine[b], shapes[b])))


def freecad_change(cabinet, edit_name, edit, route):
    """One FreeCAD edit on one cabinet, through a reload (FreeCAD saved over the model) or a merge (Napkin changed the
    model too since the version FreeCAD opened). Returns the outcome's words."""
    label = f"{cabinet} x FreeCAD's {edit_name} ({route})"
    kind = CABINETS[cabinet]
    path = os.path.join(tmp, "freecad", cabinet.replace(" ", "-"), edit_name.replace(" ", "-"), route, "Cabinet.FCStd")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    PY_ERRORS.clear()
    s = _napkin_cabinet(path, kind)
    try:
        if route == "reload":
            shapes = fc.edit_in_freecad(path, edit)
            info = s.reload_outside()
            followed = {"mv"} if info.get("ties_moved") or info.get("tie_notes") else set()
            check(f"{label}: never a Python error", not PY_ERRORS, PY_ERRORS)
            differ = _solids_differ(s, shapes, followed)
            check(f"{label}: every board is FreeCAD's solid", not differ, (differ, info.get("in_freecad")))
            live = snap(s)
            if s.dirty:                         # serve saves what the reload marked as needing it
                s.save()
            s.close()
            with closing(Session(path)) as again:
                reopened = snap(again)
            check(f"{label}: the file holds what the reload shows", reopened == live, diff(live, reopened))
            return "read back" if info.get("in_freecad") else "kept whole"
        base = path + ".base.FCStd"
        shutil.copyfile(path, base)
        ops = [e["op"] for e in s.applied]
        s.sync(ops + [NAPKIN_MOVE])
        s.save()
        opened = base + ".opened.FCStd"
        shutil.copyfile(base, opened)
        shapes = fc.edit_in_freecad(base, edit)
        added = _added_by(opened, base)
        os.replace(base, path)
        info = s.record_freecad_save(None, analyze=True)
        check(f"{label}: never a Python error", not PY_ERRORS, PY_ERRORS)
        merge = info.get("merge_kind")
        if merge == "auto_merged":
            followed = {"mv"} if info.get("tie_notes") else set()
            differ = _solids_differ(s, {b: sh for b, sh in shapes.items() if b != "far"}, followed)
            check(f"{label}: merged, every board FreeCAD changed is FreeCAD's solid", not differ, differ)
            far = s.model.world_shape(s.model.body("far")).BoundBox.ZMin
            check(f"{label}: merged, Napkin's own move kept", abs(far - 50) < 1e-6, far)
            return "merged"
        reason = info.get("clash_reason") or "; ".join(str(c) for c in info.get("clashes", []))
        check(f"{label}: can't merge, and says why in words", merge in ("cannot_merge", "clash") and reason.strip()
              and not PYTHON_ERROR.match(reason), (merge, reason))
        named = set(re.findall(r"(\w+), added in FreeCAD", reason))
        wrong = sorted(named - added)
        key = (cabinet, edit_name, route)
        if key in KNOWN_FREECAD or (cabinet, "*", route) in KNOWN_FREECAD:
            why = KNOWN_FREECAD.get(key) or KNOWN_FREECAD[(cabinet, "*", route)]
            print(f"crossing: known ({why}): {label}: {reason}", flush=True)
        else:
            check(f"{label}: what it says FreeCAD added, FreeCAD added in this save", not wrong, (wrong, reason))
        return "can't merge: " + reason
    finally:
        if s.doc is not None and s.doc.Name in App.listDocuments():
            s.close()


_WORKER = []


def through_the_worker(cabinet, edit_name, edit):
    """As the window does it (H838): FreeCAD saves over the model, the window syncs an action of its own and asks for
    the reload; on a model with a Plans page a save comes first (Export > Plans, or closing), which records FreeCAD's
    file. Without one, that save is Keep Napkin's (FreeCAD's file goes aside, A36) and no reload follows. It must answer,
    and merge or say why in words."""
    from test_link import Window, start_worker, sync as link_sync
    label = f"{cabinet} x FreeCAD's {edit_name} (through the worker)"
    if not _WORKER:
        _WORKER.append(start_worker(os.path.join(tmp, "worker"), SERVE_IDLE_EXIT="600"))
    folder = os.path.join(tmp, "worker", cabinet.replace(" ", "-"), edit_name.replace(" ", "-"))
    os.makedirs(folder, exist_ok=True)
    path, out = os.path.join(folder, "Cabinet.FCStd"), os.path.join(folder, "out")
    _napkin_cabinet(path, CABINETS[cabinet]).close()
    w = Window(_WORKER[0].port)
    try:
        opened = w.ask({"cmd": "open", "model": path}, "open")
        ops = [e["op"] if isinstance(e, dict) and "op" in e else e for e in opened.get("ops", [])]
        copy = path + ".fc.FCStd"
        shutil.copyfile(path, copy)
        fc.edit_in_freecad(copy, edit)
        os.replace(copy, path)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            msg = w.wait("outside_save", timeout=max(0.1, deadline - time.monotonic()))
            if msg and msg.get("model") == path:
                break
        link_sync(w, path, ops + [NAPKIN_MOVE], outdir=out)
        flushed = w.ask({"cmd": "flush", "model": path}, "flush") if "plans" in CABINETS[cabinet] else {"ok": True}
        r = w.ask({"cmd": "reload", "model": path, "outdir": out, "branch": True}, "reload")
        check(f"{label}: the save and the reload are answered", flushed.get("ok") and r.get("ok"),
              (flushed.get("error"), r.get("error")))
        reason = r.get("clash_reason", "") or "; ".join(str(c) for c in r.get("clashes", []))
        said = r.get("merge_kind") == "auto_merged" or (reason.strip() and not PYTHON_ERROR.match(reason))
        check(f"{label}: merged, or says why in words", said, (r.get("merge_kind"), reason, r.get("error")))
        return r.get("merge_kind") or r.get("error", "")
    finally:
        w.close()


# Crossings of FreeCAD's edits known to fail today, (cabinet, edit or "*", route) -> why; none since H842 (T603).
KNOWN_FREECAD = {}


# ---------------- which crossings run ----------------
def handler_files():
    """op type -> the worker file its op_ method is in."""
    out = {}
    for name in dir(Model):
        if name.startswith("op_"):
            out[name[3:]] = os.path.relpath(inspect.getsourcefile(getattr(Model, name)), os.path.dirname(HERE))
    return out


def changed_files():
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
    try:
        import test_scope
        return test_scope.changed_files(os.path.dirname(HERE))
    except Exception:
        return None


FREECAD_FILES = {"worker/come_back.py", "worker/session.py", "worker/serve.py", "worker/plane_fit.py"}


def plan():
    every = os.environ.get("CROSSING_ALL") == "1" or os.environ.get("GATE_FULL") == "1"
    only = {tuple(x.split(":", 1)) for x in os.environ.get("CROSSING_ONLY", "").split(",") if ":" in x}
    pairs = [(m, r) for r in RECIPES for m in MODELS] + [
        (c, ("freecad", f"{e[0]} ({route})", (e, route))) for e in FREECAD_EDITS
        for route in ("reload", "merge", "through the worker") for c in CABINETS]
    if only:
        return [(m, r) for m, r in pairs if any(fnmatch(m, a) and fnmatch(r[1], b) for a, b in only)], None, "CROSSING_ONLY"
    if every:
        return pairs, None, "every crossing"
    files = handler_files()
    changed = set(changed_files() or ())
    files["freecad"] = next(iter(FREECAD_FILES & changed), None)
    first = [(m, r) for m, r in pairs if files.get(r[0]) in changed]
    rest = [(m, r) for m, r in pairs if (m, r) not in first]
    # round the rest by recipe so a short budget still sees every model
    return first + rest, float(os.environ.get("CROSSING_BUDGET_S", "60")), (
        f"{len(first)} crossings of actions whose code changed, then the rest within the budget")


# ---------------- run ----------------
contracts = collect_contracts()
covered = {r[0] for r in RECIPES}
for op_type in sorted(contracts):
    check(f"{op_type} has a recipe here", op_type in covered,
          f"add a ({op_type!r}, '<name>', lambda site: [ops]) line to RECIPES in worker/test_actions_on_awkward_models.py")

pairs, budget, how = plan()
print(f"crossing: {len(pairs)} crossings ({how}){'' if budget is None else f', budget {budget:.0f} s'}", flush=True)
crossings, outcome, skipped = {}, {}, []
t_start = time.perf_counter()
for n, (model_name, (op_type, recipe, make)) in enumerate(pairs):
    if n and n % 25 == 0:                       # featuretest.sh stops a test silent for FEATURE_IDLE_LIMIT
        print(f"crossing: {n} of {len(pairs)} in {time.perf_counter() - t_start:.0f} s", flush=True)
    if budget is not None and time.perf_counter() - t_start > budget:
        skipped.append((model_name, recipe))
        continue
    try:
        if op_type == "freecad":
            (edit_name, edit), route = make
            change = through_the_worker if route == "through the worker" else (
                lambda c, n, e: freecad_change(c, n, e, route))
            outcome[(model_name, recipe)] = {"status": "ok", "message": change(model_name, edit_name, edit)}
            continue
        if model_name not in crossings:
            crossings[model_name] = Crossing(model_name, MODELS[model_name])
        last = crossings[model_name].run(op_type, recipe, make)
        if last is not None:
            outcome[(model_name, recipe)] = last
    except Exception:
        check(f"{model_name} x {recipe}: ran", False, traceback.format_exc(limit=5))
for c in crossings.values():
    c.s.close()
for worker in _WORKER:
    worker.stop()

# a sample refused on the plain board tests nothing; one that must be refused must be, everywhere
for e in FREECAD_EDITS:
    for c in CABINETS:
        said = {r: outcome.get((c, f"{e[0]} ({r})"), {}).get("message") for r in ("reload", "merge")}
        if all(said.values()):
            print(f"crossing: {c} x FreeCAD's {e[0]}: reload {said['reload']}; merge {said['merge']}", flush=True)
for op_type, recipe, _ in RECIPES:
    seen = {m: outcome[(m, recipe)] for m in MODELS if (m, recipe) in outcome}
    if recipe in MUST_REFUSE:
        check(f"{recipe}: refused in words on every model", all(e["status"] != "ok" for e in seen.values()),
              {m: e["status"] for m, e in seen.items()})
    elif len(seen) == len(MODELS):
        check(f"{recipe}: works on some model, so the crossing tests something",
              any(e["status"] == "ok" for e in seen.values()), {m: e.get("message") for m, e in seen.items()})
counts = {}
for (m, recipe), e in outcome.items():
    if "(" in recipe:
        continue
    counts.setdefault(recipe, [0, 0])[e["status"] != "ok"] += 1
print("crossing: accepted / refused per recipe: " + ", ".join(f"{r} {a}/{f}" for r, (a, f) in sorted(counts.items())),
      flush=True)
refusals = sorted((m, r, e.get("message", "")[:120]) for (m, r), e in outcome.items() if e["status"] != "ok"
                  and "(" not in r
                  and r not in MUST_REFUSE)
for m, r, msg in refusals:
    print(f"crossing: refused: {m} x {r}: {msg}", flush=True)
if skipped:
    print(f"crossing: {len(skipped)} crossings left for the night run (budget spent)", flush=True)
print(f"crossing: {len(outcome)} crossings in {time.perf_counter() - T0:.1f} s", flush=True)
print(f"ACTIONS ON AWKWARD MODELS TESTS: {R[0]} passed, {R[1]} failed", flush=True)
os._exit(1 if R[1] else 0)

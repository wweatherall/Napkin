"""Build the Moravian workbench natively through Napkin's operation pipeline.

Generates:
  - 04_Napkin_Drawings/moravian-workbench-napkin.FCStd (with embedded NapkinJournal 0.2)
  - probes/moravian-napkin/ops.json (portable Napkin op list for inspection / replay)

Every board, joinery feature, mirror, linked copy, assembly, rename, and wood
material is produced strictly through Napkin's Session.sync(ops) pipeline with
zero direct FreeCAD geometry construction.

Run from the Napkin repo root:
    python3 tools/freecad_probe.py probes/moravian-napkin/build.py
"""
import json
import math
import os
import shutil
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "worker"))

import FreeCAD as App  # noqa: E402
import Part  # noqa: E402
from journal_file import read_journal  # noqa: E402
from op_contracts import validate  # noqa: E402
from session import Session  # noqa: E402

# ---------------------------------------------------------------------------
# Measurements (from the documented 88 x 24 x 36 in Portable Moravian Bench)
# All internal Napkin op coordinates are Z-up mm; display units are set to
# imperial fractional inches (in-frac:1/16).
# ---------------------------------------------------------------------------
BENCH_LEN = 2235.2          # 88 in
TOP_W = 355.6               # 14 in
TRAY_W = 254.0              # 10 in
BENCH_D = TOP_W + TRAY_W    # 24 in = 609.6 mm
TRAY_WALL = 25.4            # 1 in
TOP_THICK = 88.9            # 3.5 in
BENCH_H = 914.4             # 36 in
LEG_H = BENCH_H - TOP_THICK  # 32.5 in = 825.5 mm

SPLAY_DEG = 15.0
SPLAY = math.radians(SPLAY_DEG)
COS15 = math.cos(SPLAY)
SIN15 = math.sin(SPLAY)
TAN15 = math.tan(SPLAY)

LEG_THICK = 79.375          # 3.125 in along Y
LEG_STOCK_W = 101.6         # 4.0 in perp to leg edges
LEFT_OVERHANG = 79.187
RIGHT_OVERHANG = 430.792
TRESTLE_SPAN = BENCH_LEN - LEFT_OVERHANG - RIGHT_OVERHANG  # 1725.221 mm
TRESTLE_MID_X = LEFT_OVERHANG + TRESTLE_SPAN / 2.0         # 941.7975 mm
MID_Y = BENCH_D / 2.0                                      # 304.8 mm

LEG_FOOT_X = LEG_STOCK_W / COS15         # 105.184060 mm
LEG_SPLAY_RUN = LEG_H * TAN15            # 221.192058 mm
LEG_OUTER_LEN = LEG_H / COS15            # 854.620487 mm
LEG_INNER_TOP_X = LEFT_OVERHANG + LEG_FOOT_X + LEG_SPLAY_RUN  # 405.563118 mm

# Short stretchers (leg-aligned v, u coordinates)
TOP_STR_DROP = 72.788
TOP_STR_U = LEG_OUTER_LEN - TOP_STR_DROP  # 781.832487 mm
TOP_STR_V0 = 25.4                         # 1.0 in
TOP_STR_THICK = 50.8                      # 2.0 in
TOP_STR_TENON_V0 = 31.75                  # 1.25 in
TOP_STR_TENON_THICK = 38.1                # 1.5 in

MID_STR_U = 488.145
MID_STR_W = 77.7875                       # 3-1/16 in
MID_STR_THICK = 41.275                    # 1-5/8 in
MID_STR_TENON_V0 = 19.05                  # 3/4 in
MID_STR_TENON_THICK = 22.225              # 7/8 in

BOT_STR_U = 35.707
BOT_STR_W = 65.0875                       # 2-9/16 in
BOT_STR_THICK = 25.4                      # 1.0 in
BOT_STR_INSET = 25.4                      # 1.0 in half-blind inset
BOT_STR_NECK_W = 26.9875                  # 1-1/16 in
BOT_STR_TAIL_W = 58.7375                  # 2-5/16 in

# Long stretchers
LONG_STR_Z = 184.369
LONG_STR_H = 101.6                        # 4.0 in
FRONT_STR_THICK = 69.85                   # 2.75 in
BACK_STR_THICK = 63.5                     # 2.50 in
TENON_THICK = 28.575                      # 1.125 in
TENON_FRONT_OFF = 15.875                  # 0.625 in
TENON_OVERHANG = 247.65                   # 9.75 in
LONG_STR_X0 = LEFT_OVERHANG + LEG_FOOT_X + LONG_STR_Z * TAN15
LONG_SHOULDER_SPAN = TRESTLE_SPAN - 2.0 * LEG_FOOT_X - 2.0 * LONG_STR_Z * TAN15
LONG_SHOULDER_SHIFT = LONG_STR_H * TAN15

# Tusk wedges & angled wedge mortises
WEDGE_LEN = 222.25                        # 8.75 in
WEDGE_THICK = 9.525                       # 3/8 in
WEDGE_TOP_W = 50.8                        # 2.0 in
WEDGE_HEAD_FLAT = 22.225                  # 7/8 in
WEDGE_SHARP_TIP_W = 34.925                # 1-3/8 in
WEDGE_TOP_FILLET_R = 11.1125              # 7/16 in
WEDGE_BOT_FILLET_R = 10.04
WEDGE_DRAW_CLEAR = 4.7625                 # 3/16 in
WEDGE_ABOVE_STR = 65.181
WEDGE_TAPER_SLOPE = (WEDGE_TOP_W - WEDGE_SHARP_TIP_W) / (WEDGE_LEN - WEDGE_HEAD_FLAT)
WEDGE_TOP_Z = LONG_STR_Z + LONG_STR_H + WEDGE_ABOVE_STR
WEDGE_LEFT_TOP_X = LEFT_OVERHANG + WEDGE_TOP_Z * TAN15

WEDGE_ALONG_BOT = (
    LONG_STR_H + WEDGE_ABOVE_STR + (WEDGE_TOP_W + WEDGE_TAPER_SLOPE * WEDGE_HEAD_FLAT) * SIN15
) / (COS15 + WEDGE_TAPER_SLOPE * SIN15)
WEDGE_ALONG_TOP = (
    WEDGE_ABOVE_STR + (WEDGE_TOP_W + WEDGE_TAPER_SLOPE * WEDGE_HEAD_FLAT) * SIN15
) / (COS15 + WEDGE_TAPER_SLOPE * SIN15)
WEDGE_MORT_BOT_DIST = (
    LEG_FOOT_X
    - (LONG_STR_H + WEDGE_ABOVE_STR) * TAN15
    + WEDGE_ALONG_BOT * SIN15
    + (WEDGE_TOP_W - WEDGE_TAPER_SLOPE * (WEDGE_ALONG_BOT - WEDGE_HEAD_FLAT)) * COS15
)
WEDGE_MORT_TOP_DIST = (
    LEG_FOOT_X
    - (LONG_STR_H + WEDGE_ABOVE_STR) * TAN15
    + WEDGE_ALONG_TOP * SIN15
    + (WEDGE_TOP_W - WEDGE_TAPER_SLOPE * (WEDGE_ALONG_TOP - WEDGE_HEAD_FLAT)) * COS15
)

# Leg vise & backer
VISE_X = 321.696
VISE_CHOP_W = 203.2                       # 8.0 in
VISE_CHOP_THICK = 63.5                    # 2.5 in
VISE_CHOP_H = BENCH_H - LONG_STR_Z        # 730.031 mm
VISE_CHOP_BOT_TAPER = 25.4                # 1.0 in
VISE_CHOP_BOT_TAPER_H = 165.1             # 6.5 in
VISE_CHOP_TOP_BEVEL_H = 41.048
VISE_CHOP_TOP_SIDE_BEVEL_H = 165.1        # 6.5 in
VISE_CHOP_TOP_BEVEL_INSET = 19.085
VISE_CHOP_TOP_THICK = 31.75               # 1.25 in

VISE_GUIDE_W = 25.4                       # 1.0 in
VISE_GUIDE_H = 50.8                       # 2.0 in
VISE_GUIDE_LEN = 457.2                    # 18.0 in

VISE_SCREW_DROP = 228.6                   # 9.0 in
VISE_SCREW_Z = BENCH_H - VISE_SCREW_DROP  # 685.8 mm
VISE_SCREW_DIA = 57.15                    # 2.25 in
VISE_SCREW_SHAFT_LEN = 469.9              # 18.5 in
VISE_HUB_ACROSS_CORNERS = 95.25           # 3.75 in
VISE_HUB_LEN = 114.3                      # 4.5 in
VISE_HANDLE_LEN = 428.625                 # 16.875 in
VISE_HANDLE_DIA = 34.925                  # 1.375 in
VISE_HANDLE_BORE_DIA = 35.0
VISE_HANDLE_ANGLE_DEG = 30.0
VISE_HANDLE_TOP_EXT = 77.757

BACKER_LEFT_OFF = 6.35                    # 0.25 in
BACKER_RIGHT_OFF = 12.7                   # 0.5 in
BACKER_LEFT_X = VISE_X - BACKER_LEFT_OFF  # 315.346 mm
BACKER_W = VISE_CHOP_W + BACKER_LEFT_OFF + BACKER_RIGHT_OFF  # 222.25 mm
BACKER_TENON_Y0 = 25.4                    # 1.0 in
BACKER_TENON_THICK = 19.05                # 0.75 in
BACKER_TOP_TENON_H = 18.57
BACKER_BOT_TENON_H = 19.05                # 0.75 in
BACKER_MORTISE_DEPTH = 22.225             # 7/8 in
BACKER_LEFT_KNEE_Z = (BACKER_LEFT_X - LEFT_OVERHANG - LEG_FOOT_X) / TAN15


def leg_xz(v, u):
    """Map left-leg local (v across from outer face, u along leg) to world (X, Z)."""
    return (
        LEFT_OVERHANG + u * SIN15 + v * COS15,
        u * COS15 - v * SIN15,
    )


def leg_pt(v, y, u):
    x, z = leg_xz(v, u)
    return [x, y, z]


def norm3(v):
    l = math.hypot(*v)
    return [c / l for c in v]


def cross3(a, b):
    return [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]


def sub3(a, b):
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]


def add3(a, b):
    return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]


def scale3(a, s):
    return [a[0] * s, a[1] * s, a[2] * s]


def dot3(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def orient_outline(pts, normal):
    """Ensure polygon vertices wind counter-clockwise around `normal`."""
    n = norm3(normal)
    acc = [0.0, 0.0, 0.0]
    p0 = pts[0]
    for i in range(1, len(pts) - 1):
        c = cross3(sub3(pts[i], p0), sub3(pts[i + 1], p0))
        acc = add3(acc, c)
    return list(reversed(pts)) if dot3(acc, n) < 0 else list(pts)


class OpBuilder:
    def __init__(self):
        self.ops = []
        self._n = 0

    def _id(self, prefix):
        self._n += 1
        return f"{prefix}{self._n}"

    def add(self, op):
        problem = validate(op)
        if problem:
            raise ValueError(f"Contract check failed for {op['id']} ({op['type']}): {problem}")
        self.ops.append(op)
        return op["id"]

    def rect_free(self, origin, normal, size, x=None, corner=(0.0, 0.0)):
        op = {
            "id": self._id("r"),
            "type": "rect",
            "plane": {"origin": list(origin), "normal": norm3(normal)},
            "corner": list(corner),
            "size": [float(size[0]), float(size[1])],
        }
        if x is not None:
            op["x"] = norm3(x)
        return self.add(op)

    def rect_on(self, body, normal, point, size, x=None, corner=(0.0, 0.0)):
        op = {
            "id": self._id("r"),
            "type": "rect",
            "plane": {"on": {"body": body, "normal": norm3(normal), "point": list(point)}},
            "corner": list(corner),
            "size": [float(size[0]), float(size[1])],
        }
        if x is not None:
            op["x"] = norm3(x)
        return self.add(op)

    def circle_free(self, origin, normal, radius):
        return self.add({
            "id": self._id("c"),
            "type": "circle",
            "plane": {"origin": list(origin), "normal": norm3(normal)},
            "radius": float(radius),
        })

    def polygon_free(self, origin, normal, radius, sides, x=None):
        op = {
            "id": self._id("pg"),
            "type": "polygon",
            "plane": {"origin": list(origin), "normal": norm3(normal)},
            "radius": float(radius),
            "sides": int(sides),
        }
        if x is not None:
            op["x"] = norm3(x)
        return self.add(op)

    def polygon_on(self, body, normal, point, radius, sides, x=None):
        op = {
            "id": self._id("pg"),
            "type": "polygon",
            "plane": {"on": {"body": body, "normal": norm3(normal), "point": list(point)}},
            "radius": float(radius),
            "sides": int(sides),
        }
        if x is not None:
            op["x"] = norm3(x)
        return self.add(op)

    def new_board_rect(self, rect_id, distance, body):
        self.add({
            "id": self._id("nb"),
            "type": "new_board",
            "target": {"rect": rect_id},
            "distance": float(distance),
            "body": body,
        })
        return body

    def new_board_region(self, pts, normal, distance, body):
        n = norm3(normal)
        self.add({
            "id": self._id("nb"),
            "type": "new_board",
            "target": {"region": {"outline": orient_outline(pts, n), "normal": n}},
            "distance": float(distance),
            "body": body,
        })
        return body

    def push_rect(self, rect_id, distance, through=False):
        op = {
            "id": self._id("pp"),
            "type": "push_pull",
            "target": {"rect": rect_id},
            "distance": float(distance),
        }
        if through:
            op["through"] = True
        return self.add(op)

    def push_face_region(self, body, normal, point, pts, distance, through=False):
        n = norm3(normal)
        op = {
            "id": self._id("pp"),
            "type": "push_pull",
            "target": {
                "face": {"body": body, "normal": n, "point": list(point)},
                "region": {"outline": orient_outline(pts, n), "normal": n},
            },
            "distance": float(distance),
        }
        if through:
            op["through"] = True
        return self.add(op)

    def hole(self, body, normal, point, center, diameter, depth_type="through", depth=None):
        op = {
            "id": self._id("h"),
            "type": "hole",
            "face": {"body": body, "normal": norm3(normal), "point": list(point)},
            "center": list(center),
            "diameter": float(diameter),
            "depth_type": depth_type,
        }
        if depth is not None:
            op["depth"] = float(depth)
        return self.add(op)

    def fillet(self, targets, radius):
        return self.add({
            "id": self._id("f"),
            "type": "fillet",
            "targets": targets,
            "radius": float(radius),
        })

    def chamfer(self, targets, size, kind="equal", size2=None, flip=False):
        op = {
            "id": self._id("ch"),
            "type": "chamfer",
            "targets": targets,
            "size": float(size),
            "kind": kind,
        }
        if size2 is not None:
            op["size2"] = float(size2)
        if flip:
            op["flip"] = True
        return self.add(op)

    def solid(self, kind, targets):
        return self.add({
            "id": self._id("s"),
            "type": "solid",
            "kind": kind,
            "targets": list(targets),
        })

    def move_copy(self, targets, vector, new_ids):
        return self.add({
            "id": self._id("mv"),
            "type": "move",
            "targets": list(targets),
            "vector": list(vector),
            "copy": True,
            "new_ids": list(new_ids),
        })

    def rotate(self, targets, centre, axis, angle, copy=False, new_ids=None):
        op = {
            "id": self._id("rot"),
            "type": "rotate",
            "targets": list(targets),
            "centre": list(centre),
            "axis": norm3(axis),
            "angle": float(angle),
        }
        if copy:
            op["copy"] = True
        if new_ids:
            op["new_ids"] = list(new_ids)
        return self.add(op)

    def mirror(self, targets, point, normal, new_ids, group):
        return self.add({
            "id": self._id("mir"),
            "type": "mirror",
            "targets": list(targets),
            "plane": {"point": list(point), "normal": norm3(normal)},
            "new_ids": list(new_ids),
            "group": group,
        })

    def make_assembly(self, targets, new_id, name):
        return self.add({
            "id": self._id("asm"),
            "type": "make_assembly",
            "targets": list(targets),
            "new_id": new_id,
            "name": name,
        })

    def rename(self, kind, object_id, label):
        return self.add({
            "id": self._id("rn"),
            "type": "rename",
            "kind": kind,
            "object_id": object_id,
            "label": label,
        })

    def set_material(self, targets, material):
        return self.add({
            "id": self._id("mat"),
            "type": "set_material",
            "targets": list(targets),
            "material": material,
        })


def build_ops():
    b = OpBuilder()

    # -----------------------------------------------------------------------
    # 1. Bench Top (88" x 14" x 3.5" slab + underside blind mortise for Backer)
    # -----------------------------------------------------------------------
    r_top = b.rect_free([0.0, 0.0, LEG_H], [0, 0, 1], [BENCH_LEN, TOP_W], x=[1, 0, 0])
    b.new_board_rect(r_top, TOP_THICK, "b_top")
    # Underside mortise: X=[LEG_INNER_TOP_X .. VISE_X + VISE_CHOP_W], Y=[25.4 .. 44.45], depth 22.225
    # On bottom face (normal=[0,0,-1], x=[1,0,0]), ey = n x x = [0,-1,0], so start at Y=44.45!
    r_top_mort = b.rect_on(
        "b_top", [0, 0, -1],
        [LEG_INNER_TOP_X, BACKER_TENON_Y0 + BACKER_TENON_THICK, LEG_H],
        [VISE_X + VISE_CHOP_W - LEG_INNER_TOP_X, BACKER_TENON_THICK],
        x=[1, 0, 0],
    )
    b.push_rect(r_top_mort, -BACKER_MORTISE_DEPTH)

    # -----------------------------------------------------------------------
    # 2. Tool Tray (88" x 10" x 3.5", open front, 1" walls & floor)
    # -----------------------------------------------------------------------
    r_tray = b.rect_free([0.0, TOP_W, LEG_H], [0, 0, 1], [BENCH_LEN, TRAY_W], x=[1, 0, 0])
    b.new_board_rect(r_tray, TOP_THICK, "b_tray")
    r_tray_cut = b.rect_on(
        "b_tray", [0, 0, 1],
        [TRAY_WALL, TOP_W, BENCH_H],
        [BENCH_LEN - 2.0 * TRAY_WALL, TRAY_W - TRAY_WALL],
        x=[1, 0, 0],
    )
    b.push_rect(r_tray_cut, -(TOP_THICK - TRAY_WALL))

    # -----------------------------------------------------------------------
    # 3. Front-Left Splayed Leg (15 deg, 4 joinery cuts) + live mirrors & link
    # -----------------------------------------------------------------------
    leg_outline = [
        [LEFT_OVERHANG, 0.0, 0.0],
        [LEFT_OVERHANG + LEG_FOOT_X, 0.0, 0.0],
        [LEG_INNER_TOP_X, 0.0, LEG_H],
        [LEFT_OVERHANG + LEG_SPLAY_RUN, 0.0, LEG_H],
    ]
    b.new_board_region(leg_outline, [0, 1, 0], LEG_THICK, "b_leg_fl")

    # 3a. Open-top through-bridle slot on front face Y=0
    v_b0 = TOP_STR_TENON_V0
    v_b1 = TOP_STR_TENON_V0 + TOP_STR_TENON_THICK
    bridle_pts = [
        leg_pt(v_b0, 0.0, TOP_STR_U),
        leg_pt(v_b1, 0.0, TOP_STR_U),
        leg_pt(v_b1, 0.0, LEG_OUTER_LEN + v_b1 * TAN15),
        leg_pt(v_b0, 0.0, LEG_OUTER_LEN + v_b0 * TAN15),
    ]
    b.push_face_region("b_leg_fl", [0, -1, 0], leg_pt(50.0, 0.0, 400.0), bridle_pts, -LEG_THICK, through=True)

    # 3b. Mid-short-stretcher through-mortise on front face Y=0
    v_m0 = MID_STR_TENON_V0
    v_m1 = MID_STR_TENON_V0 + MID_STR_TENON_THICK
    mid_mort_pts = [
        leg_pt(v_m0, 0.0, MID_STR_U),
        leg_pt(v_m1, 0.0, MID_STR_U),
        leg_pt(v_m1, 0.0, MID_STR_U + MID_STR_W),
        leg_pt(v_m0, 0.0, MID_STR_U + MID_STR_W),
    ]
    b.push_face_region("b_leg_fl", [0, -1, 0], leg_pt(50.0, 0.0, 400.0), mid_mort_pts, -LEG_THICK, through=True)

    # 3c. Half-blind dovetail socket on outer splayed face (v=0, normal=[-COS15, 0, SIN15])
    u_mid = BOT_STR_U + BOT_STR_W / 2.0
    dt_pts = [
        leg_pt(0.0, BOT_STR_INSET, u_mid - BOT_STR_TAIL_W / 2.0),
        leg_pt(0.0, LEG_THICK, u_mid - BOT_STR_NECK_W / 2.0),
        leg_pt(0.0, LEG_THICK, u_mid + BOT_STR_NECK_W / 2.0),
        leg_pt(0.0, BOT_STR_INSET, u_mid + BOT_STR_TAIL_W / 2.0),
    ]
    b.push_face_region(
        "b_leg_fl", [-COS15, 0.0, SIN15], leg_pt(0.0, 40.0, 400.0), dt_pts, -BOT_STR_THICK
    )

    # 3d. Enclosed horizontal long-stretcher through-mortise (Solid Subtract)
    # Napkin sketches live on board faces (no interior offset plane), and this mortise
    # runs horizontally along X through a 15-deg splayed leg at Y=[15.875..44.450].
    # Note: for normal=[0,1,0] and x=[1,0,0], ey = n x x = [0,0,-1], so start at Z top!
    mort_x0 = LEFT_OVERHANG + LONG_STR_Z * TAN15 - 15.0
    mort_w = LEG_FOOT_X + LONG_STR_H * TAN15 + 30.0
    r_leg_mort = b.rect_free(
        [mort_x0, TENON_FRONT_OFF, LONG_STR_Z + LONG_STR_H], [0, 1, 0], [mort_w, LONG_STR_H], x=[1, 0, 0]
    )
    b.new_board_rect(r_leg_mort, TENON_THICK, "b_cut_leg_mort")
    b.solid("subtract", ["b_cut_leg_mort", "b_leg_fl"])

    # Live copies & mirrors of Leg_FL (all 4 legs share one master definition!)
    b.rotate(["b_leg_fl"], [TRESTLE_MID_X, MID_Y, 0.0], [0, 0, 1], 180.0, copy=True, new_ids=["b_leg_br"])
    b.mirror(["b_leg_fl"], [0.0, MID_Y, 0.0], [0, 1, 0], ["b_leg_bl"], "mg_left_legs")
    b.mirror(["b_leg_br"], [0.0, MID_Y, 0.0], [0, 1, 0], ["b_leg_fr"], "mg_right_legs")

    # -----------------------------------------------------------------------
    # 4. Short Stretchers (left trestle + 180-deg live linked right trestle)
    # -----------------------------------------------------------------------
    # 4a. Short Top Stretcher (center beam + front/back bridle tenons)
    st_v0, st_v1 = TOP_STR_V0, TOP_STR_V0 + TOP_STR_THICK
    st_center_pts = [
        leg_pt(st_v0, LEG_THICK, TOP_STR_U),
        leg_pt(st_v1, LEG_THICK, TOP_STR_U),
        leg_pt(st_v1, LEG_THICK, LEG_OUTER_LEN + st_v1 * TAN15),
        leg_pt(st_v0, LEG_THICK, LEG_OUTER_LEN + st_v0 * TAN15),
    ]
    b.new_board_region(st_center_pts, [0, 1, 0], BENCH_D - 2.0 * LEG_THICK, "b_st_l")
    st_tenon_front = [
        leg_pt(v_b0, LEG_THICK, TOP_STR_U),
        leg_pt(v_b1, LEG_THICK, TOP_STR_U),
        leg_pt(v_b1, LEG_THICK, LEG_OUTER_LEN + v_b1 * TAN15),
        leg_pt(v_b0, LEG_THICK, LEG_OUTER_LEN + v_b0 * TAN15),
    ]
    b.push_face_region(
        "b_st_l", [0, -1, 0], leg_pt(50.0, LEG_THICK, 810.0), st_tenon_front, LEG_THICK
    )
    st_tenon_back = [[p[0], BENCH_D - LEG_THICK, p[2]] for p in st_tenon_front]
    b.push_face_region(
        "b_st_l", [0, 1, 0], leg_pt(50.0, BENCH_D - LEG_THICK, 810.0), st_tenon_back, LEG_THICK
    )
    b.rotate(["b_st_l"], [TRESTLE_MID_X, MID_Y, 0.0], [0, 0, 1], 180.0, copy=True, new_ids=["b_st_r"])

    # 4b. Mid Short Stretcher (flush-outer rail + front/back through-tenons)
    ms_center_pts = [
        leg_pt(0.0, LEG_THICK, MID_STR_U),
        leg_pt(MID_STR_THICK, LEG_THICK, MID_STR_U),
        leg_pt(MID_STR_THICK, LEG_THICK, MID_STR_U + MID_STR_W),
        leg_pt(0.0, LEG_THICK, MID_STR_U + MID_STR_W),
    ]
    b.new_board_region(ms_center_pts, [0, 1, 0], BENCH_D - 2.0 * LEG_THICK, "b_ms_l")
    ms_tenon_front = [
        leg_pt(v_m0, LEG_THICK, MID_STR_U),
        leg_pt(v_m1, LEG_THICK, MID_STR_U),
        leg_pt(v_m1, LEG_THICK, MID_STR_U + MID_STR_W),
        leg_pt(v_m0, LEG_THICK, MID_STR_U + MID_STR_W),
    ]
    b.push_face_region(
        "b_ms_l", [0, -1, 0], leg_pt(20.0, LEG_THICK, MID_STR_U + 30.0), ms_tenon_front, LEG_THICK
    )
    ms_tenon_back = [[p[0], BENCH_D - LEG_THICK, p[2]] for p in ms_tenon_front]
    b.push_face_region(
        "b_ms_l", [0, 1, 0], leg_pt(20.0, BENCH_D - LEG_THICK, MID_STR_U + 30.0), ms_tenon_back, LEG_THICK
    )
    b.rotate(["b_ms_l"], [TRESTLE_MID_X, MID_Y, 0.0], [0, 0, 1], 180.0, copy=True, new_ids=["b_ms_r"])

    # 4c. Short Bottom Stretcher (single-pad half-blind dovetailed rail on outer 15-deg plane)
    u_bot = BOT_STR_U
    u_top = BOT_STR_U + BOT_STR_W
    sb_pts = [
        leg_pt(0.0, BOT_STR_INSET, u_mid - BOT_STR_TAIL_W / 2.0),
        leg_pt(0.0, LEG_THICK, u_mid - BOT_STR_NECK_W / 2.0),
        leg_pt(0.0, LEG_THICK, u_bot),
        leg_pt(0.0, BENCH_D - LEG_THICK, u_bot),
        leg_pt(0.0, BENCH_D - LEG_THICK, u_mid - BOT_STR_NECK_W / 2.0),
        leg_pt(0.0, BENCH_D - BOT_STR_INSET, u_mid - BOT_STR_TAIL_W / 2.0),
        leg_pt(0.0, BENCH_D - BOT_STR_INSET, u_mid + BOT_STR_TAIL_W / 2.0),
        leg_pt(0.0, BENCH_D - LEG_THICK, u_mid + BOT_STR_NECK_W / 2.0),
        leg_pt(0.0, BENCH_D - LEG_THICK, u_top),
        leg_pt(0.0, LEG_THICK, u_top),
        leg_pt(0.0, LEG_THICK, u_mid + BOT_STR_NECK_W / 2.0),
        leg_pt(0.0, BOT_STR_INSET, u_mid + BOT_STR_TAIL_W / 2.0),
    ]
    b.new_board_region(sb_pts, [COS15, 0.0, -SIN15], BOT_STR_THICK, "b_sb_l")
    b.rotate(["b_sb_l"], [TRESTLE_MID_X, MID_Y, 0.0], [0, 0, 1], 180.0, copy=True, new_ids=["b_sb_r"])

    # -----------------------------------------------------------------------
    # 5. Long Stretchers (Front & Back: 15-deg shoulders, integral tenons,
    #    angled 15-deg/10.46-deg tusk-wedge mortises, Backer bottom mortise)
    # -----------------------------------------------------------------------
    def add_long_stretcher(bid, y0, thick, tenon_y0, wedge_y0, has_backer_mortise):
        # Center beam with true 15-deg angled shoulders
        beam_pts = [
            [LONG_STR_X0, y0, LONG_STR_Z],
            [LONG_STR_X0 + LONG_SHOULDER_SPAN, y0, LONG_STR_Z],
            [LONG_STR_X0 + LONG_SHOULDER_SPAN - LONG_SHOULDER_SHIFT, y0, LONG_STR_Z + LONG_STR_H],
            [LONG_STR_X0 + LONG_SHOULDER_SHIFT, y0, LONG_STR_Z + LONG_STR_H],
        ]
        b.new_board_region(beam_pts, [0, 1, 0], thick, bid)

        # Integral full-length through-tenon beam unioned into stretcher Body
        # Note: for normal=[0,1,0] and x=[1,0,0], ey = [0,0,-1], so start at Z top!
        tenon_id = f"{bid}_tenon_tmp"
        r_ten = b.rect_free(
            [LONG_STR_X0 - TENON_OVERHANG, tenon_y0, LONG_STR_Z + LONG_STR_H],
            [0, 1, 0],
            [LONG_SHOULDER_SPAN + 2.0 * TENON_OVERHANG, LONG_STR_H],
            x=[1, 0, 0],
        )
        b.new_board_rect(r_ten, TENON_THICK, tenon_id)
        b.solid("union", [bid, tenon_id])

        # Left & right angled tusk-wedge mortises (Solid Subtract)
        ext = 5.0
        for side in ("l", "r"):
            if side == "l":
                in_b = -LEG_FOOT_X + WEDGE_DRAW_CLEAR
                in_t = in_b + LONG_SHOULDER_SHIFT
                out_b = -WEDGE_MORT_BOT_DIST
                out_t = -WEDGE_MORT_TOP_DIST
                wpts = [
                    [LONG_STR_X0 + out_b - (out_t - out_b) * (ext / LONG_STR_H), wedge_y0, LONG_STR_Z - ext],
                    [LONG_STR_X0 + in_b - (in_t - in_b) * (ext / LONG_STR_H), wedge_y0, LONG_STR_Z - ext],
                    [LONG_STR_X0 + in_t + (in_t - in_b) * (ext / LONG_STR_H), wedge_y0, LONG_STR_Z + LONG_STR_H + ext],
                    [LONG_STR_X0 + out_t + (out_t - out_b) * (ext / LONG_STR_H), wedge_y0, LONG_STR_Z + LONG_STR_H + ext],
                ]
            else:
                in_b = LONG_SHOULDER_SPAN + LEG_FOOT_X - WEDGE_DRAW_CLEAR
                in_t = in_b - LONG_SHOULDER_SHIFT
                out_b = LONG_SHOULDER_SPAN + WEDGE_MORT_BOT_DIST
                out_t = LONG_SHOULDER_SPAN + WEDGE_MORT_TOP_DIST
                wpts = [
                    [LONG_STR_X0 + in_b - (in_t - in_b) * (ext / LONG_STR_H), wedge_y0, LONG_STR_Z - ext],
                    [LONG_STR_X0 + out_b - (out_t - out_b) * (ext / LONG_STR_H), wedge_y0, LONG_STR_Z - ext],
                    [LONG_STR_X0 + out_t + (out_t - out_b) * (ext / LONG_STR_H), wedge_y0, LONG_STR_Z + LONG_STR_H + ext],
                    [LONG_STR_X0 + in_t + (in_t - in_b) * (ext / LONG_STR_H), wedge_y0, LONG_STR_Z + LONG_STR_H + ext],
                ]
            cut_id = f"{bid}_wcut_{side}"
            b.new_board_region(wpts, [0, 1, 0], WEDGE_THICK, cut_id)
            b.solid("subtract", [cut_id, bid])

        if has_backer_mortise:
            r_bm = b.rect_on(
                bid, [0, 0, 1],
                [VISE_X + 6.35, BACKER_TENON_Y0, LONG_STR_Z + LONG_STR_H],
                [VISE_CHOP_W - 6.35, BACKER_TENON_THICK],
                x=[1, 0, 0],
            )
            b.push_rect(r_bm, -BACKER_MORTISE_DEPTH)

    add_long_stretcher(
        "b_front_str", 0.0, FRONT_STR_THICK, TENON_FRONT_OFF,
        TENON_FRONT_OFF + WEDGE_THICK, has_backer_mortise=True,
    )
    add_long_stretcher(
        "b_back_str", BENCH_D - BACK_STR_THICK, BACK_STR_THICK,
        BENCH_D - TENON_FRONT_OFF - TENON_THICK,
        BENCH_D - TENON_FRONT_OFF - 2.0 * WEDGE_THICK, has_backer_mortise=False,
    )

    # -----------------------------------------------------------------------
    # 6. Tusk Wedges (4x live linked copies, filleted outer corners, +-15 deg)
    # -----------------------------------------------------------------------
    wy_fl = TENON_FRONT_OFF + WEDGE_THICK  # 25.4 mm
    wx0, wz0 = WEDGE_LEFT_TOP_X, WEDGE_TOP_Z
    wedge_pts = [
        [wx0, wy_fl, wz0],
        [wx0, wy_fl, wz0 - WEDGE_LEN],
        [wx0 - WEDGE_SHARP_TIP_W, wy_fl, wz0 - WEDGE_LEN],
        [wx0 - WEDGE_TOP_W, wy_fl, wz0 - WEDGE_HEAD_FLAT],
        [wx0 - WEDGE_TOP_W, wy_fl, wz0],
    ]
    b.new_board_region(wedge_pts, [0, 1, 0], WEDGE_THICK, "b_wedge_fl")
    b.fillet([{
        "body": "b_wedge_fl",
        "a": [wx0 - WEDGE_TOP_W, wy_fl, wz0],
        "b": [wx0 - WEDGE_TOP_W, wy_fl + WEDGE_THICK, wz0],
    }], WEDGE_TOP_FILLET_R)
    b.fillet([{
        "body": "b_wedge_fl",
        "a": [wx0 - WEDGE_SHARP_TIP_W, wy_fl, wz0 - WEDGE_LEN],
        "b": [wx0 - WEDGE_SHARP_TIP_W, wy_fl + WEDGE_THICK, wz0 - WEDGE_LEN],
    }], WEDGE_BOT_FILLET_R)
    # Tilt +15 deg around Y so straight inner edge sits flush on outer face of Leg_FL
    b.rotate(["b_wedge_fl"], [wx0, wy_fl, wz0], [0, 1, 0], SPLAY_DEG)

    # Live App::Link copies for BL, BR, FR
    wy_bl = BENCH_D - TENON_FRONT_OFF - 2.0 * WEDGE_THICK  # 574.675 mm
    b.move_copy(["b_wedge_fl"], [0.0, wy_bl - wy_fl, 0.0], ["b_wedge_bl"])
    b.rotate(["b_wedge_fl"], [TRESTLE_MID_X, MID_Y, 0.0], [0, 0, 1], 180.0, copy=True, new_ids=["b_wedge_br"])
    b.rotate(["b_wedge_bl"], [TRESTLE_MID_X, MID_Y, 0.0], [0, 0, 1], 180.0, copy=True, new_ids=["b_wedge_fr"])

    # -----------------------------------------------------------------------
    # 7. Vise Backer (angled left edge, top tenon, split bottom tenons,
    #    parallel-guide slot, 2.25" screw through-bore)
    # -----------------------------------------------------------------------
    str_top_z = LONG_STR_Z + LONG_STR_H
    backer_pts = [
        [BACKER_LEFT_X, 0.0, str_top_z],
        [BACKER_LEFT_X + BACKER_W, 0.0, str_top_z],
        [BACKER_LEFT_X + BACKER_W, 0.0, LEG_H],
        [LEG_INNER_TOP_X, 0.0, LEG_H],
        [BACKER_LEFT_X, 0.0, BACKER_LEFT_KNEE_Z],
    ]
    b.new_board_region(backer_pts, [0, 1, 0], FRONT_STR_THICK, "b_backer")

    # Top tenon (sloped left shoulder -> Solid Union into Backer; keep exact knee at Z=LEG_H)
    top_tenon_pts = [
        [LEG_INNER_TOP_X, BACKER_TENON_Y0, LEG_H - 1.0],
        [VISE_X + VISE_CHOP_W, BACKER_TENON_Y0, LEG_H - 1.0],
        [VISE_X + VISE_CHOP_W, BACKER_TENON_Y0, LEG_H + BACKER_TOP_TENON_H],
        [LEG_INNER_TOP_X + 7.679, BACKER_TENON_Y0, LEG_H + BACKER_TOP_TENON_H],
        [LEG_INNER_TOP_X, BACKER_TENON_Y0, LEG_H],
    ]
    b.new_board_region(top_tenon_pts, [0, 1, 0], BACKER_TENON_THICK, "b_backer_top_tenon_tmp")
    b.solid("union", ["b_backer", "b_backer_top_tenon_tmp"])

    # Split bottom tenons on bottom face Z=str_top_z (normal=[0,0,-1], x=[1,0,0] -> ey=[0,-1,0])
    guide_x0 = VISE_X + VISE_CHOP_W / 2.0 - VISE_GUIDE_W / 2.0
    guide_x1 = VISE_X + VISE_CHOP_W / 2.0 + VISE_GUIDE_W / 2.0
    r_bk_bot_l = b.rect_on(
        "b_backer", [0, 0, -1],
        [BACKER_LEFT_X + 12.7, BACKER_TENON_Y0 + BACKER_TENON_THICK, str_top_z],
        [guide_x0 - (BACKER_LEFT_X + 12.7), BACKER_TENON_THICK],
        x=[1, 0, 0],
    )
    b.push_rect(r_bk_bot_l, BACKER_BOT_TENON_H)
    r_bk_bot_r = b.rect_on(
        "b_backer", [0, 0, -1],
        [guide_x1, BACKER_TENON_Y0 + BACKER_TENON_THICK, str_top_z],
        [(VISE_X + VISE_CHOP_W) - guide_x1, BACKER_TENON_THICK],
        x=[1, 0, 0],
    )
    b.push_rect(r_bk_bot_r, BACKER_BOT_TENON_H)

    # Parallel-guide through-slot (1" x 2") on front face Y=0 (normal=[0,-1,0], x=[1,0,0] -> ey=[0,0,1])
    r_bk_slot = b.rect_on(
        "b_backer", [0, -1, 0],
        [guide_x0, 0.0, str_top_z],
        [VISE_GUIDE_W, VISE_GUIDE_H],
        x=[1, 0, 0],
    )
    b.push_rect(r_bk_slot, -FRONT_STR_THICK, through=True)

    # 2.25" screw through-bore on front face Y=0
    screw_x = VISE_X + VISE_CHOP_W / 2.0
    b.hole("b_backer", [0, -1, 0], [screw_x, 0.0, VISE_SCREW_Z], [screw_x, 0.0, VISE_SCREW_Z], VISE_SCREW_DIA)

    # -----------------------------------------------------------------------
    # 8. Leg Vise Chop (bottom tapers, top front chamfer, 2 triangular corner
    #    bevels, 2.25" screw clearance bore, 1"x2"x18" parallel guide bar)
    # -----------------------------------------------------------------------
    chop_y0 = -VISE_CHOP_THICK
    chop_pts = [
        [VISE_X + VISE_CHOP_BOT_TAPER, chop_y0, LONG_STR_Z],
        [VISE_X + VISE_CHOP_W - VISE_CHOP_BOT_TAPER, chop_y0, LONG_STR_Z],
        [VISE_X + VISE_CHOP_W, chop_y0, LONG_STR_Z + VISE_CHOP_BOT_TAPER_H],
        [VISE_X + VISE_CHOP_W, chop_y0, BENCH_H],
        [VISE_X, chop_y0, BENCH_H],
        [VISE_X, chop_y0, LONG_STR_Z + VISE_CHOP_BOT_TAPER_H],
    ]
    b.new_board_region(chop_pts, [0, 1, 0], VISE_CHOP_THICK, "b_chop")

    # Top front bevel: asymmetric Chamfer (31.75 mm on top face, 41.048 mm on front face)
    b.chamfer(
        [{
            "body": "b_chop",
            "a": [VISE_X, chop_y0, BENCH_H],
            "b": [VISE_X + VISE_CHOP_W, chop_y0, BENCH_H],
        }],
        size=VISE_CHOP_THICK - VISE_CHOP_TOP_THICK,
        kind="distances",
        size2=VISE_CHOP_TOP_BEVEL_H,
    )

    # Left & right upper-front triangular corner bevel facets (Solid Subtract with oblique cutter)
    # Exact 3-point facet planes matching SketchUp faces 15 & 17:
    # Left:  P0=(VISE_X, -63.5, H-165.1), P1=(VISE_X, -31.75, H), P2=(VISE_X+19.085, -63.5, H-41.048)
    # Right: mirrored in X around VISE_X + VISE_CHOP_W/2
    for side in ("l", "r"):
        if side == "l":
            p0 = [VISE_X, chop_y0, BENCH_H - VISE_CHOP_TOP_SIDE_BEVEL_H]
            p1 = [VISE_X, chop_y0 + (VISE_CHOP_THICK - VISE_CHOP_TOP_THICK), BENCH_H]
            p2 = [VISE_X + VISE_CHOP_TOP_BEVEL_INSET, chop_y0, BENCH_H - VISE_CHOP_TOP_BEVEL_H]
            n_out = norm3(cross3(sub3(p2, p0), sub3(p1, p0)))
        else:
            rx = VISE_X + VISE_CHOP_W
            p0 = [rx, chop_y0, BENCH_H - VISE_CHOP_TOP_SIDE_BEVEL_H]
            p1 = [rx, chop_y0 + (VISE_CHOP_THICK - VISE_CHOP_TOP_THICK), BENCH_H]
            p2 = [rx - VISE_CHOP_TOP_BEVEL_INSET, chop_y0, BENCH_H - VISE_CHOP_TOP_BEVEL_H]
            n_out = norm3(cross3(sub3(p1, p0), sub3(p2, p0)))
        # Build a generous square on the exact bevel plane and extrude outward along n_out
        ref = [0.0, 0.0, 1.0] if abs(n_out[2]) < 0.9 else [1.0, 0.0, 0.0]
        ex = norm3(sub3(ref, scale3(n_out, dot3(ref, n_out))))
        ey = cross3(n_out, ex)
        s = 250.0
        sq = [
            add3(p1, add3(scale3(ex, -s), scale3(ey, -s))),
            add3(p1, add3(scale3(ex, s), scale3(ey, -s))),
            add3(p1, add3(scale3(ex, s), scale3(ey, s))),
            add3(p1, add3(scale3(ex, -s), scale3(ey, s))),
        ]
        cut_id = f"b_chop_bev_{side}"
        b.new_board_region(sq, n_out, 120.0, cut_id)
        b.solid("subtract", [cut_id, "b_chop"])

    # 2.25" screw clearance through-bore on front face Y=-63.5
    b.hole("b_chop", [0, -1, 0], [screw_x, chop_y0, VISE_SCREW_Z], [screw_x, chop_y0, VISE_SCREW_Z], VISE_SCREW_DIA)

    # Parallel guide bar (1" x 2" x 18") extending +Y from rear face Y=0 (normal=[0,1,0], x=[1,0,0] -> ey=[0,0,-1])
    r_guide = b.rect_on(
        "b_chop", [0, 1, 0],
        [guide_x0, 0.0, str_top_z + VISE_GUIDE_H],
        [VISE_GUIDE_W, VISE_GUIDE_H],
        x=[1, 0, 0],
    )
    b.push_rect(r_guide, VISE_GUIDE_LEN)

    # -----------------------------------------------------------------------
    # 9. Leg Vise Screw (2.25" shaft + 3.75" hex hub + 30-deg handle bore)
    #    Approximation: Napkin has no helix/thread-cutting op (H409), so the
    #    2-TPI wooden threads are omitted; shaft is nominal 2.25" major dia.
    # -----------------------------------------------------------------------
    c_shaft = b.circle_free([screw_x, chop_y0, VISE_SCREW_Z], [0, 1, 0], VISE_SCREW_DIA / 2.0)
    b.new_board_rect(c_shaft, VISE_SCREW_SHAFT_LEN, "b_screw")

    # Hexagonal hub extending -Y from Y=-63.5 by 114.3 mm, vertices at 30, 90, 150, 210, 270, 330 deg in XZ
    pg_hub = b.polygon_on(
        "b_screw", [0, -1, 0], [screw_x, chop_y0, VISE_SCREW_Z],
        VISE_HUB_ACROSS_CORNERS / 2.0, 6,
        x=[math.cos(math.radians(30.0)), 0.0, math.sin(math.radians(30.0))],
    )
    b.push_rect(pg_hub, VISE_HUB_LEN)

    # 30-deg handle through-bore directly on the upper-left hex flat (normal=[-0.5, 0, sqrt(3)/2])!
    hub_mid_y = chop_y0 - VISE_HUB_LEN / 2.0
    hex_inradius = (VISE_HUB_ACROSS_CORNERS / 2.0) * math.cos(math.radians(30.0))
    flat_n = [-math.sin(math.radians(VISE_HANDLE_ANGLE_DEG)), 0.0, math.cos(math.radians(VISE_HANDLE_ANGLE_DEG))]
    flat_center = [
        screw_x + flat_n[0] * hex_inradius,
        hub_mid_y,
        VISE_SCREW_Z + flat_n[2] * hex_inradius,
    ]
    b.hole("b_screw", flat_n, flat_center, flat_center, VISE_HANDLE_BORE_DIA)

    # -----------------------------------------------------------------------
    # 10. Leg Vise Handle (16.875" octagonal bar through hub at 30 deg)
    # -----------------------------------------------------------------------
    handle_z0 = VISE_SCREW_Z - (VISE_HANDLE_LEN - VISE_HANDLE_TOP_EXT)
    pg_handle = b.polygon_free(
        [screw_x, hub_mid_y, handle_z0], [0, 0, 1],
        VISE_HANDLE_DIA / 2.0, 8,
        x=[math.cos(math.radians(22.5)), math.sin(math.radians(22.5)), 0.0],
    )
    b.new_board_rect(pg_handle, VISE_HANDLE_LEN, "b_handle")
    b.rotate(["b_handle"], [screw_x, hub_mid_y, VISE_SCREW_Z], [0, 1, 0], -VISE_HANDLE_ANGLE_DEG)

    # -----------------------------------------------------------------------
    # 11. Logical Sub-Assemblies, Meaningful Part Names, and Wood Materials
    # -----------------------------------------------------------------------
    b.make_assembly(["b_leg_fl", "b_leg_bl", "b_st_l", "b_ms_l", "b_sb_l"], "asm_left_trestle", "Left Trestle")
    b.make_assembly(["b_leg_br", "b_leg_fr", "b_st_r", "b_ms_r", "b_sb_r"], "asm_right_trestle", "Right Trestle")
    b.make_assembly(["b_chop", "b_screw", "b_handle"], "asm_leg_vise", "Leg Vise")
    b.make_assembly(["b_wedge_fl", "b_wedge_bl", "b_wedge_br", "b_wedge_fr"], "asm_tusk_wedges", "Tusk Wedges")

    names = [
        ("b_top", "Top"),
        ("b_tray", "Tool Tray"),
        ("b_leg_fl", "Leg FL"),
        ("b_leg_bl", "Leg BL"),
        ("b_leg_fr", "Leg FR"),
        ("b_leg_br", "Leg BR"),
        ("b_st_l", "Short Top Stretcher L"),
        ("b_st_r", "Short Top Stretcher R"),
        ("b_ms_l", "Mid Short Stretcher L"),
        ("b_ms_r", "Mid Short Stretcher R"),
        ("b_sb_l", "Short Bottom Stretcher L"),
        ("b_sb_r", "Short Bottom Stretcher R"),
        ("b_front_str", "Front Stretcher"),
        ("b_back_str", "Back Stretcher"),
        ("b_backer", "Vise Backer"),
        ("b_chop", "Vise Chop"),
        ("b_screw", "Vise Screw"),
        ("b_handle", "Vise Handle"),
        ("b_wedge_fl", "Tusk Wedge FL"),
        ("b_wedge_bl", "Tusk Wedge BL"),
        ("b_wedge_br", "Tusk Wedge BR"),
        ("b_wedge_fr", "Tusk Wedge FR"),
    ]
    for bid, label in names:
        b.rename("board", bid, label)

    b.set_material(["b_top", "b_tray", "b_chop", "b_backer"], "hard-maple")
    b.set_material(
        ["b_leg_fl", "b_st_l", "b_ms_l", "b_sb_l", "b_front_str", "b_back_str"],
        "white-oak",
    )
    b.set_material(["b_wedge_fl", "b_screw", "b_handle"], "black-walnut")
    return b.ops


def main():
    model_path = os.path.join(ROOT, "04_Napkin_Drawings", "moravian-workbench-napkin.FCStd")
    ops_path = os.path.join(ROOT, "probes", "moravian-napkin", "ops.json")
    os.makedirs(os.path.dirname(ops_path), exist_ok=True)

    ops = build_ops()
    print(f"Prepared {len(ops)} Napkin ops (all contract-valid).", flush=True)

    with tempfile.TemporaryDirectory() as outdir:
        s = Session(model_path, fresh=True)
        s.set_units("in-frac:1/16")
        s.sync(ops)
        failed = [
            (st["id"], st["type"], st["status"], st.get("message", ""))
            for st in s.status()
            if st["status"] != "ok"
        ]
        if failed:
            print("FAILED OPS:", flush=True)
            for item in failed:
                print(" ", item, flush=True)
            raise RuntimeError(f"{len(failed)} op(s) failed")
        s.save(outdir)
        print(f"Saved {model_path} ({os.path.getsize(model_path)} bytes), rev={s.rev}", flush=True)

        # Export portable op list beside the probe notes (never as <model>.napkin.json beside .FCStd, per A44!)
        with open(ops_path, "w", encoding="utf-8") as fh:
            json.dump({"format": "oplog/0.1", "units": "mm", "display_units": "in-frac:1/16", "ops": ops}, fh, indent=2)
            fh.write("\n")

        # Verify bodies, bounds, volumes, and pairwise collisions
        bodies = s.model.bodies()
        print(f"\nVisible boards: {len(bodies)}", flush=True)
        world_solids = []
        bb_all = App.BoundBox()
        for bid, obj in sorted(bodies.items(), key=lambda kv: kv[1].Label):
            sh = s.model.world_shape(obj)
            assert not sh.isNull() and sh.isValid() and len(sh.Solids) == 1, f"Invalid solid: {bid} ({obj.Label})"
            bb = sh.BoundBox
            bb_all.add(bb)
            world_solids.append((obj.Label, bid, sh))
            print(
                f"  {obj.Label:26s} ({bid:12s}) faces={len(sh.Faces):3d} vol={sh.Volume:11.1f} "
                f"X=[{bb.XMin:8.3f},{bb.XMax:8.3f}] Y=[{bb.YMin:8.3f},{bb.YMax:8.3f}] Z=[{bb.ZMin:7.3f},{bb.ZMax:7.3f}]",
                flush=True,
            )
        print(
            f"\nOverall bounds: X=[{bb_all.XMin:.3f},{bb_all.XMax:.3f}] ({bb_all.XLength:.3f} mm / {bb_all.XLength/25.4:.3f} in) "
            f"Y=[{bb_all.YMin:.3f},{bb_all.YMax:.3f}] ({bb_all.YLength:.3f} mm / {bb_all.YLength/25.4:.3f} in) "
            f"Z=[{bb_all.ZMin:.3f},{bb_all.ZMax:.3f}] ({bb_all.ZLength:.3f} mm / {bb_all.ZLength/25.4:.3f} in)",
            flush=True,
        )

        # Pairwise collision check across all 22 solids
        collisions = []
        for i in range(len(world_solids)):
            n1, _, s1 = world_solids[i]
            for j in range(i + 1, len(world_solids)):
                n2, _, s2 = world_solids[j]
                if not s1.BoundBox.intersect(s2.BoundBox):
                    continue
                vol = s1.common(s2).Volume
                if vol > 1.0:
                    collisions.append((n1, n2, vol))
        print(f"Pairwise solid intersections > 1 mm^3: {len(collisions)}", flush=True)
        for n1, n2, vol in collisions:
            print(f"  COLLISION: {n1} x {n2} = {vol:.2f} mm^3", flush=True)
        assert not collisions, f"Found {len(collisions)} unintended solid intersections!"

        # Check embedded journal + reopen clean copy + live edit + undo!
        j = read_journal(model_path)
        assert j is not None and j["format"] == "napkin-journal/0.2" and len(j["ops"]) == len(ops)

        clean_copy = os.path.join(outdir, "reopen-copy.FCStd")
        shutil.copyfile(model_path, clean_copy)
        s2 = Session(clean_copy)
        reopened_ops = [e["op"] for e in s2.applied]
        assert len(s2.model.bodies()) == 22, f"Expected 22 bodies on reopen, got {len(s2.model.bodies())}"
        assert s2.units == "in-frac:1/16", f"Expected in-frac:1/16 units, got {s2.units}"
        assert len(reopened_ops) == len(ops), f"Expected {len(ops)} ops on reopen, got {len(reopened_ops)}"
        orig_top_vol = s2.model.world_shape(s2.model.body("b_top")).Volume
        orig_leg_fl_vol = s2.model.world_shape(s2.model.body("b_leg_fl")).Volume
        orig_leg_bl_vol = s2.model.world_shape(s2.model.body("b_leg_bl")).Volume
        orig_leg_fr_vol = s2.model.world_shape(s2.model.body("b_leg_fr")).Volume
        orig_leg_br_vol = s2.model.world_shape(s2.model.body("b_leg_br")).Volume

        # Representative edit #1: push_pull on Top (+25.4 mm length on right end), then undo
        edit_op = {
            "id": "verify_edit_top",
            "type": "push_pull",
            "target": {"face": {"body": "b_top", "normal": [1, 0, 0], "point": [BENCH_LEN, 177.8, 870.0]}},
            "distance": 25.4,
        }
        s2.sync(reopened_ops + [edit_op])
        assert s2.status()[-1]["status"] == "ok", f"Top edit failed: {s2.status()[-1]}"
        edited_top_vol = s2.model.world_shape(s2.model.body("b_top")).Volume
        expected_delta = TOP_W * TOP_THICK * 25.4
        assert abs((edited_top_vol - orig_top_vol) - expected_delta) < 10.0, (
            f"Top edit volume delta mismatch: {edited_top_vol - orig_top_vol} vs {expected_delta}"
        )
        s2.sync(reopened_ops)
        assert all(st["status"] == "ok" for st in s2.status())
        undone_top_vol = s2.model.world_shape(s2.model.body("b_top")).Volume
        assert abs(undone_top_vol - orig_top_vol) < 1.0, "Top undo did not restore original volume"

        # Representative edit #2: drill a 3/4 in hole in Leg_FL -> verify ALL 4 legs update live, then undo!
        leg_hole_pt = leg_pt(50.8, 0.0, 650.0)
        edit_leg = {
            "id": "verify_edit_leg_live",
            "type": "hole",
            "face": {"body": "b_leg_fl", "normal": [0, -1, 0], "point": leg_hole_pt},
            "center": leg_hole_pt,
            "diameter": 19.05,
            "depth_type": "through",
        }
        s2.sync(reopened_ops + [edit_leg])
        assert s2.status()[-1]["status"] == "ok", f"Leg live edit failed: {s2.status()[-1]}"
        for lid, before_v in (
            ("b_leg_fl", orig_leg_fl_vol),
            ("b_leg_bl", orig_leg_bl_vol),
            ("b_leg_fr", orig_leg_fr_vol),
            ("b_leg_br", orig_leg_br_vol),
        ):
            after_v = s2.model.world_shape(s2.model.body(lid)).Volume
            assert before_v - after_v > 20000.0, f"Live propagation missed {lid}: delta={before_v - after_v}"
        s2.sync(reopened_ops)
        assert all(st["status"] == "ok" for st in s2.status())
        for lid, before_v in (
            ("b_leg_fl", orig_leg_fl_vol),
            ("b_leg_bl", orig_leg_bl_vol),
            ("b_leg_fr", orig_leg_fr_vol),
            ("b_leg_br", orig_leg_br_vol),
        ):
            after_v = s2.model.world_shape(s2.model.body(lid)).Volume
            assert abs(after_v - before_v) < 1.0, f"Undo failed to restore {lid}"
        print(
            "\nReopen + live edit + undo verification PASSED:\n"
            f"  - Reopened clean copy: {len(s2.model.bodies())} boards, {len(reopened_ops)} ops, units={s2.units}\n"
            f"  - Top +1 in push_pull delta: {edited_top_vol - orig_top_vol:.1f} mm^3 (expected {expected_delta:.1f}), undone cleanly\n"
            "  - Leg FL 3/4 in through-hole propagated live to all 4 legs (FL, BL, FR, BR) and undid cleanly!",
            flush=True,
        )


main()

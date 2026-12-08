"""Connect (Loft): PartDesign::AdditiveLoft between drawings and board faces (H373, T295).

Checks:
- Two parallel rects (volume matches probe A, zero twist)
- Rect to circle on parallel planes (volume matches probe G)
- Rect to tilted circle (volume matches probe B)
- Three sections smooth vs ruled (bowed smooth bbox XMax ~120 vs kinked ruled ~80, probe C)
- Loft from a board's top face as one solid in the board's Body
- Live section edit (changing circle radius updates loft volume)
- Undo removes loft cleanly; save & reopen keeps sections linked to drawings
- Loft from a component member's face updates linked siblings
- Refusals: coplanar sections, crossing sections, loft from a LinearPattern row host face."""
import math
import os
import tempfile

import FreeCAD as App

from scenario.context import ok
from session import Session

requires = ()


def run(ctx):
    S = ctx.S
    m = S.model

    # 1. Two parallel rects (probe A: 60x40 at (0,0,0) -> 30x30 at (80,5,100), vol = 160000.0)
    ops_a = ctx.FIX + [
        {"id": "lf_ra1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [60, 40]},
        {"id": "lf_ra2", "type": "rect", "plane": {"origin": [80, 5, 100], "normal": [0, 0, 1]}, "size": [30, 30]},
        {"id": "lf_a", "type": "loft", "sections": [{"rect": "lf_ra1"}, {"rect": "lf_ra2"}], "body": "b_lf_a"},
    ]
    S.sync(ops_a)
    st = S.status()
    sh_a = m.world_shape(m.body("b_lf_a")) if m.body("b_lf_a") else None
    ctx.check("loft two parallel rects matches probe A volume (160000, zero twist)",
              ok(st, 3)[1] and sh_a is not None and len(sh_a.Solids) == 1 and abs(sh_a.Volume - 160000.0) < 1.0,
              (st[-1], sh_a.Volume if sh_a else None))

    # 2. Rect to circle on parallel planes (probe G: 40x40 at z=0 -> circle r=15 at (20,20,80), vol = 90326.3)
    ops_g = ctx.FIX + [
        {"id": "lf_rg1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [40, 40]},
        {"id": "lf_cg2", "type": "circle", "plane": {"origin": [20, 20, 80], "normal": [0, 0, 1]}, "radius": 15},
        {"id": "lf_g", "type": "loft", "sections": [{"rect": "lf_rg1"}, {"rect": "lf_cg2"}], "body": "b_lf_g"},
    ]
    S.sync(ops_g)
    st = S.status()
    sh_g = m.world_shape(m.body("b_lf_g")) if m.body("b_lf_g") else None
    ctx.check("loft rect to circle matches probe G volume (90326.3)",
              ok(st, 3)[1] and sh_g is not None and len(sh_g.Solids) == 1 and abs(sh_g.Volume - 90326.3) < 5.0,
              (st[-1], sh_g.Volume if sh_g else None))

    # 3. Rect to tilted circle (probe B: 60x40 at z=0 -> circle r=20 at (30,0,100) tilted 60 deg around X, vol = 156153.4)
    tilt_n = [0.0, -math.sin(math.radians(60)), math.cos(math.radians(60))]
    ops_b = ctx.FIX + [
        {"id": "lf_rb1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [60, 40]},
        {"id": "lf_cb2", "type": "circle", "plane": {"origin": [30, 0, 100], "normal": tilt_n}, "radius": 20},
        {"id": "lf_b", "type": "loft", "sections": [{"rect": "lf_rb1"}, {"rect": "lf_cb2"}], "body": "b_lf_b"},
    ]
    S.sync(ops_b)
    st = S.status()
    sh_b = m.world_shape(m.body("b_lf_b")) if m.body("b_lf_b") else None
    ctx.check("loft rect to tilted circle matches probe B volume (156153.4)",
              ok(st, 3)[1] and sh_b is not None and len(sh_b.Solids) == 1 and abs(sh_b.Volume - 156153.4) < 5.0,
              (st[-1], sh_b.Volume if sh_b else None))

    # 4. Three sections: smooth bows past sections (XMax ~120), ruled kinks at sections (XMax ~80), probe C
    secs_3 = [
        {"id": "lf_rc1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [40, 40]},
        {"id": "lf_rc2", "type": "rect", "plane": {"origin": [40, 0, 60], "normal": [0, 0, 1]}, "size": [40, 40]},
        {"id": "lf_rc3", "type": "rect", "plane": {"origin": [0, 0, 120], "normal": [0, 0, 1]}, "size": [40, 40]},
    ]
    S.sync(ctx.FIX + secs_3 + [
        {"id": "lf_c_sm", "type": "loft", "sections": [{"rect": "lf_rc1"}, {"rect": "lf_rc2"}, {"rect": "lf_rc3"}], "body": "b_lf_sm"},
    ])
    st = S.status()
    sh_sm = m.world_shape(m.body("b_lf_sm")) if m.body("b_lf_sm") else None
    ctx.check("loft 3 sections smooth bows past middle section (XMax ~120, vol 192000)",
              ok(st, 4)[1] and sh_sm is not None and sh_sm.BoundBox.XMax > 100.0 and abs(sh_sm.Volume - 192000.0) < 5.0,
              (st[-1], (sh_sm.BoundBox.XMax, sh_sm.Volume) if sh_sm else None))

    S.sync(ctx.FIX + secs_3 + [
        {"id": "lf_c_rl", "type": "loft", "sections": [{"rect": "lf_rc1"}, {"rect": "lf_rc2"}, {"rect": "lf_rc3"}],
         "ruled": True, "body": "b_lf_rl"},
    ])
    st = S.status()
    sh_rl = m.world_shape(m.body("b_lf_rl")) if m.body("b_lf_rl") else None
    ctx.check("loft 3 sections ruled stays within section bounds (XMax ~80, vol 192000)",
              ok(st, 4)[1] and sh_rl is not None and abs(sh_rl.BoundBox.XMax - 80.0) < 0.5 and abs(sh_rl.Volume - 192000.0) < 5.0,
              (st[-1], (sh_rl.BoundBox.XMax, sh_rl.Volume) if sh_rl else None))

    # 5. Loft from a board's top face to a floating circle -> one solid in the board's Body + live edit
    ops_face = ctx.FIX + [
        {"id": "lf_base_r", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [100, 80]},
        {"id": "lf_base_b", "type": "new_board", "target": {"rect": "lf_base_r"}, "distance": 20, "body": "b_lf_base"},
        {"id": "lf_top_c", "type": "circle", "plane": {"origin": [50, 40, 80], "normal": [0, 0, 1]}, "radius": 20},
        {"id": "lf_on_face", "type": "loft",
         "sections": [{"face": {"body": "b_lf_base", "normal": [0, 0, 1], "point": [50, 40, 20]}},
                      {"rect": "lf_top_c"}]},
    ]
    S.sync(ops_face)
    st = S.status()
    b_base = m.body("b_lf_base")
    sh_face = m.world_shape(b_base) if b_base else None
    lofts = [o for o in b_base.Group if o.TypeId == "PartDesign::AdditiveLoft"] if b_base else []
    ctx.check("loft from board top face makes one solid inside the board's Body",
              ok(st, 4)[1] and len(lofts) == 1 and sh_face is not None and len(sh_face.Solids) == 1 and sh_face.Volume > 160000.0,
              (st[-1], len(lofts), sh_face.Volume if sh_face else None))

    # Live section edit: editing the circle sketch's Radius updates the loft
    vol_before = sh_face.Volume
    circ_sk = m.rect_obj("lf_top_c")
    ctx.check("loft section stays the drawing's own sketch inside the Body",
              circ_sk is not None and circ_sk in b_base.Group and circ_sk.TypeId == "Sketcher::SketchObject")
    rad_idx = next(i for i, c in enumerate(circ_sk.Constraints) if c.Type == "Radius")
    circ_sk.setDatum(rad_idx, App.Units.Quantity("30 mm"))
    m.doc.recompute()
    vol_after = m.world_shape(b_base).Volume
    ctx.check("editing a loft section sketch updates the loft live", vol_after > vol_before + 10000.0,
              (round(vol_before, 1), round(vol_after, 1)))
    circ_sk.setDatum(rad_idx, App.Units.Quantity("20 mm"))
    m.doc.recompute()

    # 6. Undo removes loft and restores standalone drawing
    S.sync(ops_face[:-1])
    ctx.check("undo removes loft and restores the board's original volume",
              abs(m.world_shape(m.body("b_lf_base")).Volume - 160000.0) < 1.0 and m.rect_obj("lf_top_c") is not None)

    # 7. Save & reopen keeps sections linked to the drawings
    tmp = tempfile.mktemp(suffix=".FCStd")
    try:
        s1 = Session(tmp, fresh=True)
        s1.sync([
            {"id": "ro_r1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [40, 40]},
            {"id": "ro_c2", "type": "circle", "plane": {"origin": [20, 20, 80], "normal": [0, 0, 1]}, "radius": 15},
            {"id": "ro_lf", "type": "loft", "sections": [{"rect": "ro_r1"}, {"rect": "ro_c2"}], "body": "b_ro"},
        ])
        s1.save()
        s1.close()
        s2 = Session(tmp, fresh=False)
        m2 = s2.model
        b2 = m2.body("b_ro")
        lofts2 = [o for o in b2.Group if o.TypeId == "PartDesign::AdditiveLoft"] if b2 else []
        r1_sk = m2.rect_obj("ro_r1")
        c2_sk = m2.rect_obj("ro_c2")
        linked = (len(lofts2) == 1 and lofts2[0].Profile[0] == r1_sk
                  and any(s[0] == c2_sk for s in lofts2[0].Sections))
        v_reopen = m2.world_shape(b2).Volume if b2 else 0.0
        if c2_sk is not None:
            rad_idx2 = next(i for i, c in enumerate(c2_sk.Constraints) if c.Type == "Radius")
            c2_sk.setDatum(rad_idx2, App.Units.Quantity("25 mm"))
            m2.doc.recompute()
        v_edited = m2.world_shape(b2).Volume if b2 else 0.0
        ctx.check("reopened loft keeps sections linked to the drawings and recomputes live",
                  linked and abs(v_reopen - 90326.3) < 5.0 and v_edited > v_reopen + 10000.0,
                  (linked, round(v_reopen, 1), round(v_edited, 1)))
        s2.close()
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)

    # 8. Loft from a component member's face updates linked copies
    ops_comp = ctx.FIX + [
        {"id": "lc_r", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [60, 40]},
        {"id": "lc_b", "type": "new_board", "target": {"rect": "lc_r"}, "distance": 20, "body": "b_lc1"},
        {"id": "lc_a", "type": "make_assembly", "targets": ["b_lc1"], "new_id": "a_lc"},
        {"id": "lc_mv", "type": "move", "targets": ["b_lc1"], "vector": [200, 0, 0], "copy": True,
         "new_ids": ["b_lc2"], "groups": {"a_lc": "a_lc2"}},
        {"id": "lc_c", "type": "circle", "plane": {"origin": [30, 20, 70], "normal": [0, 0, 1]}, "radius": 15},
        {"id": "lc_lf", "type": "loft",
         "sections": [{"face": {"body": "b_lc1", "normal": [0, 0, 1], "point": [30, 20, 20]}},
                      {"rect": "lc_c"}]},
    ]
    S.sync(ops_comp)
    st = S.status()
    v1 = m.world_shape(m.body("b_lc1")).Volume if m.body("b_lc1") else 0.0
    v2 = m.world_shape(m.body("b_lc2")).Volume if m.body("b_lc2") else 0.0
    ctx.check("loft from a component member's face updates linked copy too",
              ok(st, 6)[1] and v1 > 48000.0 and abs(v1 - v2) < 1.0, (st[-1], round(v1, 1), round(v2, 1)))

    # 9. Refusal: loft from a LinearPattern row host face
    ops_row = ctx.FIX + [
        {"id": "lr_r", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [40, 40]},
        {"id": "lr_b", "type": "new_board", "target": {"rect": "lr_r"}, "distance": 20, "body": "b_lr"},
        {"id": "lr_mv", "type": "move", "targets": ["b_lr"], "vector": [80, 0, 0], "copy": True, "count": 2,
         "new_ids": ["b_lr2", "b_lr3"]},
        {"id": "lr_c", "type": "circle", "plane": {"origin": [20, 20, 60], "normal": [0, 0, 1]}, "radius": 10},
        {"id": "lr_lf", "type": "loft",
         "sections": [{"face": {"body": "b_lr", "normal": [0, 0, 1], "point": [20, 20, 20]}},
                      {"rect": "lr_c"}]},
    ]
    S.sync(ops_row)
    st = S.status()
    ctx.check("loft from a row host face is refused cleanly",
              st[-1]["status"] != "ok" and "row" in st[-1].get("message", "").lower(), st[-1])

    # 10. Refusals: coplanar sections & crossing sections
    S.sync(ctx.FIX + [
        {"id": "lc_p1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [40, 40]},
        {"id": "lc_p2", "type": "rect", "plane": {"origin": [60, 0, 0], "normal": [0, 0, 1]}, "size": [20, 20]},
        {"id": "lc_p_lf", "type": "loft", "sections": [{"rect": "lc_p1"}, {"rect": "lc_p2"}], "body": "b_lc_p"},
    ])
    st = S.status()
    ctx.check("coplanar consecutive sections are refused with reason and leave nothing",
              st[-1]["status"] != "ok" and "same plane" in st[-1].get("message", "").lower() and "b_lc_p" not in m.bodies(),
              st[-1])

    S.sync(ctx.FIX + [
        {"id": "lc_x1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [40, 40]},
        {"id": "lc_x2", "type": "rect", "plane": {"origin": [0, 20, -20], "normal": [0, 1, 0]}, "size": [40, 40]},
        {"id": "lc_x_lf", "type": "loft", "sections": [{"rect": "lc_x1"}, {"rect": "lc_x2"}], "body": "b_lc_x"},
    ])
    st = S.status()
    ctx.check("crossing sections are refused with reason and leave nothing",
              st[-1]["status"] != "ok" and "cross" in st[-1].get("message", "").lower() and "b_lc_x" not in m.bodies(),
              st[-1])

    # ---------------- Sweep along a path (H374, T295) ----------------

    # 11. Rect swept along line + arc (bent lamination), with edit, undo, and reopen
    ops_sweep_la = ctx.FIX + [
        {"id": "sw_r1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [20, 20]},
        {"id": "sw_l1", "type": "line", "plane": {"origin": [10, 10, 0], "normal": [0, 1, 0]}, "end": [10, 10, 50]},
        {"id": "sw_a1", "type": "arc", "plane": {"origin": [10, 10, 50], "normal": [0, 1, 0]},
         "mid": [27.5735931288, 10, 92.4264068712], "end": [70, 10, 110]},
        {"id": "sw_1", "type": "sweep", "profile": {"rect": "sw_r1"}, "path": ["sw_l1", "sw_a1"], "body": "b_sw1"},
    ]
    S.sync(ops_sweep_la)
    st = S.status()
    b_sw1 = m.body("b_sw1")
    sh_sw1 = m.world_shape(b_sw1) if b_sw1 else None
    ctx.check("sweep rect along line + arc builds one valid solid",
              ok(st, 4)[1] and b_sw1 is not None and len(sh_sw1.Solids) == 1 and sh_sw1.Volume > 50000.0,
              (st[-1], sh_sw1.Volume if sh_sw1 else 0.0))

    # Undo the sweep op -> body removed, drawings remain
    S.sync(ops_sweep_la[:-1])
    ctx.check("undoing sweep removes its body while keeping the path drawings",
              "b_sw1" not in m.bodies() and m.drawing("sw_l1") is not None and m.drawing("sw_a1") is not None,
              m.bodies())

    # Edit path, save and reopen -> still follows path drawings
    tmp_sw = tempfile.mktemp(suffix=".FCStd")
    try:
        sw_s1 = Session(tmp_sw, fresh=True)
        sw_s1.sync([
            {"id": "sw_r1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [20, 20]},
            {"id": "sw_l1", "type": "line", "plane": {"origin": [10, 10, 0], "normal": [0, 1, 0]}, "end": [10, 10, 50]},
            {"id": "sw_a1", "type": "arc", "plane": {"origin": [10, 10, 50], "normal": [0, 1, 0]},
             "mid": [27.5735931288, 10, 92.4264068712], "end": [70, 10, 110]},
            {"id": "sw_1", "type": "sweep", "profile": {"rect": "sw_r1"}, "path": ["sw_l1", "sw_a1"], "body": "b_sw1"},
        ])
        v_before_sw = sw_s1.model.world_shape(sw_s1.model.body("b_sw1")).Volume
        sw_s1.sync([
            {"id": "sw_r1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [20, 20]},
            {"id": "sw_l1", "type": "line", "plane": {"origin": [10, 10, 0], "normal": [0, 1, 0]}, "end": [10, 10, 70]},
            {"id": "sw_a1", "type": "arc", "plane": {"origin": [10, 10, 70], "normal": [0, 1, 0]},
             "mid": [27.5735931288, 10, 112.4264068712], "end": [70, 10, 130]},
            {"id": "sw_1", "type": "sweep", "profile": {"rect": "sw_r1"}, "path": ["sw_l1", "sw_a1"], "body": "b_sw1"},
        ])
        sh_edit = sw_s1.model.world_shape(sw_s1.model.body("b_sw1"))
        ctx.check("editing the sweep path updates the swept solid",
                  sh_edit.BoundBox.ZMax > 135.0 and sh_edit.Volume > v_before_sw,
                  (sh_edit.BoundBox.ZMax, sh_edit.Volume))
        sw_s1.save()
        sw_s1.close()

        sw_s2 = Session(tmp_sw, fresh=False)
        rm = sw_s2.model
        rb_sw1 = rm.body("b_sw1")
        r_pipe = next((o for o in rb_sw1.Group if o.TypeId == "PartDesign::AdditivePipe"), None) if rb_sw1 else None
        r_sb = next((o for o in rb_sw1.Group if o.TypeId == "PartDesign::SubShapeBinder"), None) if rb_sw1 else None
        ctx.check("reopened sweep keeps live AdditivePipe and SubShapeBinder",
                  rb_sw1 is not None and r_pipe is not None and r_sb is not None and len(rm.world_shape(rb_sw1).Solids) == 1,
                  (r_pipe, r_sb))
        sw_s2.close()
    finally:
        if os.path.exists(tmp_sw):
            os.remove(tmp_sw)

    # 12. Rect swept along a cubic B-spline curve
    ops_curve = ctx.FIX + [
        {"id": "swc_r", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [16, 16]},
        {"id": "swc_c", "type": "curve", "plane": {"origin": [8, 8, 0], "normal": [0, 1, 0]},
         "poles": [[8, 8, 0], [8, 8, 40], [40, 8, 60], [60, 8, 100]]},
        {"id": "swc_1", "type": "sweep", "profile": {"rect": "swc_r"}, "path": ["swc_c"], "body": "b_swc"},
    ]
    S.sync(ops_curve)
    b_swc = m.body("b_swc")
    sh_swc = m.world_shape(b_swc) if b_swc else None
    ctx.check("sweep rect along a curve builds one valid solid",
              ok(S.status(), 3)[1] and b_swc is not None and len(sh_swc.Solids) == 1 and sh_swc.BoundBox.ZMax > 95.0,
              (S.status()[-1], sh_swc.BoundBox if sh_swc else None))

    # 13. Profile on a board's face swept along line joins into that board's Body
    ops_face_sweep = ctx.FIX + [
        {"id": "swf_r0", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [80, 60]},
        {"id": "swf_b0", "type": "new_board", "target": {"rect": "swf_r0"}, "distance": 20, "body": "b_swf0"},
        {"id": "swf_r1", "type": "rect",
         "plane": {"on": {"body": "b_swf0", "normal": [0, 0, 1], "point": [40, 30, 20]}},
         "corner": [20, 20], "size": [20, 20]},
        {"id": "swf_l1", "type": "line", "plane": {"origin": [30, 30, 20], "normal": [0, 1, 0]}, "end": [30, 30, 70]},
        {"id": "swf_1", "type": "sweep", "profile": {"rect": "swf_r1"}, "path": ["swf_l1"]},
    ]
    S.sync(ops_face_sweep)
    sh_swf = m.world_shape(m.body("b_swf0"))
    ctx.check("sweep from a profile on a board's face joins into that board's Body",
              ok(S.status(), 5)[1] and len(sh_swf.Solids) == 1 and sh_swf.BoundBox.ZMax > 69.0,
              (S.status()[-1], sh_swf.BoundBox))

    # 14. Snapping gap <= 0.001 mm joins; larger gap is refused naming the gap
    ops_tiny_gap = ctx.FIX + [
        {"id": "swg_r", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [20, 20]},
        {"id": "swg_l1", "type": "line", "plane": {"origin": [10, 10, 0], "normal": [0, 1, 0]}, "end": [10, 10, 50]},
        {"id": "swg_l2", "type": "line", "plane": {"origin": [10, 10, 50.0008], "normal": [0, 1, 0]}, "end": [50, 10, 80]},
        {"id": "swg_1", "type": "sweep", "profile": {"rect": "swg_r"}, "path": ["swg_l1", "swg_l2"], "body": "b_swg"},
    ]
    S.sync(ops_tiny_gap)
    sh_swg = m.world_shape(m.body("b_swg")) if m.body("b_swg") else None
    ctx.check("sweep joins path pieces with <= 0.001 mm snapping gap",
              ok(S.status(), 4)[1] and sh_swg is not None and len(sh_swg.Solids) == 1,
              S.status()[-1])

    ops_big_gap = ctx.FIX + [
        {"id": "swbg_r", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [20, 20]},
        {"id": "swbg_l1", "type": "line", "plane": {"origin": [10, 10, 0], "normal": [0, 1, 0]}, "end": [10, 10, 50]},
        {"id": "swbg_l2", "type": "line", "plane": {"origin": [10, 10, 52], "normal": [0, 1, 0]}, "end": [50, 10, 80]},
        {"id": "swbg_1", "type": "sweep", "profile": {"rect": "swbg_r"}, "path": ["swbg_l1", "swbg_l2"], "body": "b_swbg"},
    ]
    S.sync(ops_big_gap)
    st = S.status()
    ctx.check("sweep refuses path pieces with gap > 0.001 mm, naming the gap and leaving nothing",
              st[-1]["status"] != "ok" and "2.000 mm" in st[-1].get("message", "") and "b_swbg" not in m.bodies(),
              st[-1])

    # 15. Refusals: path not starting on profile's plane, and bend tighter than profile
    ops_off_plane = ctx.FIX + [
        {"id": "swo_r", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [20, 20]},
        {"id": "swo_l", "type": "line", "plane": {"origin": [10, 10, 15], "normal": [0, 1, 0]}, "end": [10, 10, 65]},
        {"id": "swo_1", "type": "sweep", "profile": {"rect": "swo_r"}, "path": ["swo_l"], "body": "b_swo"},
    ]
    S.sync(ops_off_plane)
    st = S.status()
    ctx.check("sweep refuses path that does not start on the profile's plane",
              st[-1]["status"] != "ok" and "plane" in st[-1].get("message", "").lower() and "b_swo" not in m.bodies(),
              st[-1])

    ops_tight = ctx.FIX + [
        {"id": "swt_r", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [40, 40]},
        {"id": "swt_a", "type": "arc", "plane": {"origin": [20, 20, 0], "normal": [0, 1, 0]},
         "mid": [22.9289321881, 20, 7.0710678119], "end": [30, 20, 10]},
        {"id": "swt_1", "type": "sweep", "profile": {"rect": "swt_r"}, "path": ["swt_a"], "body": "b_swt"},
    ]
    S.sync(ops_tight)
    st = S.status()
    ctx.check("sweep refuses bend tighter than the profile and leaves nothing",
              st[-1]["status"] != "ok" and "b_swt" not in m.bodies(),
              st[-1])

    # ---------------- To a point (H375, T294) ----------------

    # 16. Pyramid on a rect (probe B2: 100x100x20 board + 100x100 top rect lofted to (50,50,70), vol = 366666.7)
    ops_pt_pyr = ctx.FIX + [
        {"id": "pt_b_r", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [100, 100]},
        {"id": "pt_b", "type": "new_board", "target": {"rect": "pt_b_r"}, "distance": 20, "body": "b_pt_pyr"},
        {"id": "pt_top_r", "type": "rect",
         "plane": {"on": {"body": "b_pt_pyr", "normal": [0, 0, 1], "point": [0, 0, 20]}},
         "size": [100, 100]},
        {"id": "pt_pyr", "type": "loft", "sections": [{"rect": "pt_top_r"}], "apex": [50, 50, 70]},
    ]
    S.sync(ops_pt_pyr)
    sh_pyr = m.world_shape(m.body("b_pt_pyr")) if m.body("b_pt_pyr") else None
    ctx.check("to a point: pyramid on rect matches probe B2 volume (366666.7)",
              ok(S.status(), 5)[1] and sh_pyr is not None and len(sh_pyr.Solids) == 1
              and abs(sh_pyr.Volume - (200000.0 + 50.0 * 10000.0 / 3.0)) < 1.0,
              (S.status()[-1], sh_pyr.Volume if sh_pyr else None))

    # 17. Cone on a circle (r=30, h=60 -> vol = pi * 900 * 60 / 3)
    ops_pt_cone = ctx.FIX + [
        {"id": "pt_c", "type": "circle", "plane": {"origin": [40, 40, 0], "normal": [0, 0, 1]}, "radius": 30},
        {"id": "pt_cone", "type": "loft", "sections": [{"rect": "pt_c"}], "apex": [40, 40, 60], "body": "b_pt_cone"},
    ]
    S.sync(ops_pt_cone)
    sh_cone = m.world_shape(m.body("b_pt_cone")) if m.body("b_pt_cone") else None
    exp_cone = math.pi * 30.0 * 30.0 * 60.0 / 3.0
    ctx.check("to a point: cone on circle matches exact volume (pi*r^2*h/3)",
              ok(S.status(), 3)[1] and sh_cone is not None and len(sh_cone.Solids) == 1
              and abs(sh_cone.Volume - exp_cone) < 25.0,
              (S.status()[-1], sh_cone.Volume if sh_cone else None, exp_cone))

    # 18. Pyramid dimple cut into a board (probe F: 100x100x20 board, 40x40 rect at (30,30,20), apex (50,50,8), vol = 193600.0)
    ops_pt_cut = ctx.FIX + [
        {"id": "pt_cut_br", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [100, 100]},
        {"id": "pt_cut_b", "type": "new_board", "target": {"rect": "pt_cut_br"}, "distance": 20, "body": "b_pt_cut"},
        {"id": "pt_cut_r", "type": "rect",
         "plane": {"on": {"body": "b_pt_cut", "normal": [0, 0, 1], "point": [30, 30, 20]}},
         "size": [40, 40]},
        {"id": "pt_dimple", "type": "loft", "sections": [{"rect": "pt_cut_r"}], "apex": [50, 50, 8], "cut": True},
    ]
    S.sync(ops_pt_cut)
    sh_cut = m.world_shape(m.body("b_pt_cut")) if m.body("b_pt_cut") else None
    ctx.check("to a point: dimple cut matches probe F volume (193600.0)",
              ok(S.status(), 5)[1] and sh_cut is not None and len(sh_cut.Solids) == 1
              and abs(sh_cut.Volume - 193600.0) < 1.0,
              (S.status()[-1], sh_cut.Volume if sh_cut else None))

    # 19. Free apex off-centre + moving the apex by editing + save/reopen (A03) + undo
    ops_pt_free = ctx.FIX + [
        {"id": "pt_f_r", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [100, 100]},
        {"id": "pt_f", "type": "loft", "sections": [{"rect": "pt_f_r"}], "apex": [120, 80, 60], "body": "b_pt_free"},
    ]
    S.sync(ops_pt_free)
    sh_free = m.world_shape(m.body("b_pt_free")) if m.body("b_pt_free") else None
    ctx.check("to a point: free off-centre apex builds skewed pyramid (XMax=120, vol=200000)",
              ok(S.status(), 3)[1] and sh_free is not None and abs(sh_free.BoundBox.XMax - 120.0) < 0.1
              and abs(sh_free.Volume - 200000.0) < 1.0,
              (S.status()[-1], (sh_free.BoundBox.XMax, sh_free.Volume) if sh_free else None))

    # Edit apex sketch Placement directly and recompute (probe G), then restore so journal matches live (G09)
    b_free = m.body("b_pt_free")
    apex_sk = [o for o in b_free.Group if o.Label == "Apex"][0]
    apex_sk.Placement = App.Placement(App.Vector(120, 80, 90), App.Rotation())
    m.doc.recompute()
    sh_free_edit = m.world_shape(b_free)
    ctx.check("to a point: moving apex sketch recomputes pyramid volume (300000)",
              abs(sh_free_edit.Volume - 300000.0) < 1.0 and abs(sh_free_edit.BoundBox.ZMax - 90.0) < 0.1,
              (sh_free_edit.Volume, sh_free_edit.BoundBox.ZMax))
    apex_sk.Placement = App.Placement(App.Vector(120, 80, 60), App.Rotation())
    m.doc.recompute()

    # Save & reopen keeps apex where it was (A03)
    tmp_pt = tempfile.mktemp(suffix=".FCStd")
    try:
        s1 = Session(tmp_pt, fresh=True)
        s1.sync([
            {"id": "pt_ro_r", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [100, 100]},
            {"id": "pt_ro", "type": "loft", "sections": [{"rect": "pt_ro_r"}], "apex": [120, 80, 90], "body": "b_pt_ro"},
        ])
        s1.save()
        s1.close()
        s2 = Session(tmp_pt)
        sh2 = s2.model.world_shape(s2.model.body("b_pt_ro"))
        ctx.check("to a point: save and reopen preserves apex placement and volume",
                  sh2 is not None and abs(sh2.Volume - 300000.0) < 1.0 and abs(sh2.BoundBox.ZMax - 90.0) < 0.1,
                  (sh2.Volume, sh2.BoundBox.ZMax) if sh2 else None)
        s2.close()
    finally:
        if os.path.exists(tmp_pt):
            os.remove(tmp_pt)

    # Undo removes apex loft cleanly
    S.sync(ops_pt_free)
    S.sync(ops_pt_free[:-1])
    ctx.check("to a point: undo removes apex body cleanly",
              "b_pt_free" not in m.bodies(), m.bodies())

    # 20. Refusals: apex on drawing's plane, cut through the board, cut on loose drawing
    S.sync(ctx.FIX + [
        {"id": "pt_bad_r", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [40, 40]},
        {"id": "pt_bad_1", "type": "loft", "sections": [{"rect": "pt_bad_r"}], "apex": [20, 20, 0], "body": "b_pt_bad1"},
    ])
    st = S.status()
    ctx.check("to a point: refuses apex on the drawing's plane and leaves nothing",
              st[-1]["status"] != "ok" and "plane" in st[-1].get("message", "").lower() and "b_pt_bad1" not in m.bodies(),
              st[-1])

    S.sync(ctx.FIX + [
        {"id": "pt_thru_br", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [100, 100]},
        {"id": "pt_thru_b", "type": "new_board", "target": {"rect": "pt_thru_br"}, "distance": 20, "body": "b_pt_thru"},
        {"id": "pt_thru_r", "type": "rect",
         "plane": {"on": {"body": "b_pt_thru", "normal": [0, 0, 1], "point": [30, 30, 20]}},
         "size": [40, 40]},
        {"id": "pt_thru_cut", "type": "loft", "sections": [{"rect": "pt_thru_r"}], "apex": [50, 50, -5], "cut": True},
    ])
    st = S.status()
    sh_thru = m.world_shape(m.body("b_pt_thru"))
    ctx.check("to a point: refuses cut going through the board and leaves board untouched",
              st[-1]["status"] != "ok" and "through" in st[-1].get("message", "").lower()
              and abs(sh_thru.Volume - 200000.0) < 1.0,
              (st[-1], sh_thru.Volume))

    S.sync(ctx.FIX)

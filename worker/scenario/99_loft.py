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

    S.sync(ctx.FIX)

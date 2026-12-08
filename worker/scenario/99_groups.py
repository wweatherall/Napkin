"""H376 (I103): One kind of group: cuts reach the group you're in, or the boards you selected."""
from contextlib import closing
from pathlib import Path
from scenario.context import ok, on_rect, snap
from session import Session

requires = ()

W, D, T = 100, 80, 18
BOARD_VOL = W * D * T
CUT_W, CUT_D = 20, 20
CUT_AREA = CUT_W * CUT_D


def _board(prefix, bid, origin, size=(W, D), thickness=T):
    return [
        {"id": f"{prefix}_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": list(origin)}, "size": list(size)},
        {"id": f"{prefix}_p", "type": "new_board", "target": {"rect": f"{prefix}_r"}, "distance": thickness, "body": bid},
    ]


def _stacked_three(prefix, x0, y0):
    """Three 18 mm boards stacked cleanly at z = 0..18, 18..36, 36..54 (top = b3 at z=54)."""
    return (
        _board(f"{prefix}1", f"{prefix}_b1", (x0, y0, 0))
        + _board(f"{prefix}2", f"{prefix}_b2", (x0, y0, T))
        + _board(f"{prefix}3", f"{prefix}_b3", (x0, y0, 2 * T))
    )


def run(ctx):
    FIX = ctx.FIX
    m = lambda: ctx.S.model

    # 1. Three stacked boards in a plain group: 40 mm cut from outside reaches all three;
    #    inside the group (reach=[top]) it reaches only one; undo restores all three.
    stack = _stacked_three("gp", 4000, 0) + [
        {"id": "gp_g", "type": "make_assembly", "targets": ["gp_b1", "gp_b2", "gp_b3"], "new_id": "gp_grp"},
    ]
    cut_all = stack + [
        on_rect("gp_r_all", "gp_b3", [0, 0, 1], [4040, 30, 54], [CUT_W, CUT_D]),
        {"id": "gp_cut_all", "type": "push_pull", "target": {"rect": "gp_r_all"}, "distance": -40,
         "reach": ["gp_b1", "gp_b2", "gp_b3"]},
    ]

    def check_all_and_undo(st, _a, b):
        # 40 mm down from z=54 reaches z=14: 18 mm through b3, 18 mm through b2, 4 mm into b1.
        vols = [b["boards"][k]["vol"] for k in ("gp_b3", "gp_b2", "gp_b1")]
        expected = [BOARD_VOL - CUT_AREA * 18, BOARD_VOL - CUT_AREA * 18, BOARD_VOL - CUT_AREA * 4]
        checks = [
            ok(st, len(cut_all)),
            ("40 mm group cut reaches all three stacked boards", vols == expected, (vols, expected)),
        ]
        with ctx.not_checking():
            how, _ = ctx.S.sync(FIX + cut_all[:-1])
            undone = snap(ctx.S)
        checks.append(("one undo restores all three boards",
                       how == "undid 1, applied 0"
                       and all(undone["boards"][k]["vol"] == BOARD_VOL for k in ("gp_b1", "gp_b2", "gp_b3")),
                       (how, {k: undone["boards"][k]["vol"] for k in ("gp_b1", "gp_b2", "gp_b3")})))
        return checks

    ctx.step("I103: three stacked boards in a group — 40 mm cut reaches all three (and undo)",
             FIX + cut_all, check_all_and_undo, affects={"gp_b1", "gp_b2", "gp_b3"})

    cut_one = stack + [
        on_rect("gp_r_one", "gp_b3", [0, 0, 1], [4040, 30, 54], [CUT_W, CUT_D]),
        {"id": "gp_cut_one", "type": "push_pull", "target": {"rect": "gp_r_one"}, "distance": -40,
         "reach": ["gp_b3"]},
    ]
    ctx.step("I103: inside the group (reach=[top]), a 40 mm cut reaches only the drawn board", FIX + cut_one,
             lambda st, _a, b: [
                 ok(st, len(cut_one)),
                 ("only top board is cut",
                  b["boards"]["gp_b3"]["vol"] == BOARD_VOL - CUT_AREA * 18
                  and b["boards"]["gp_b2"]["vol"] == BOARD_VOL
                  and b["boards"]["gp_b1"]["vol"] == BOARD_VOL,
                  {k: b["boards"][k]["vol"] for k in ("gp_b1", "gp_b2", "gp_b3")}),
             ], affects={"gp_b1", "gp_b2", "gp_b3"})

    # 2. Old file replay: an old op list whose plain assembly held a cut with NO reach stays on one board.
    old_file_ops = stack + [
        on_rect("gp_r_old", "gp_b3", [0, 0, 1], [4040, 30, 54], [CUT_W, CUT_D]),
        {"id": "gp_cut_old", "type": "push_pull", "target": {"rect": "gp_r_old"}, "distance": -40},
    ]
    ctx.step("I103: old op list with no reach on a plain assembly keeps single-board scope", FIX + old_file_ops,
             lambda st, _a, b: [
                 ok(st, len(old_file_ops)),
                 ("old op without reach cuts only the top board",
                  b["boards"]["gp_b3"]["vol"] == BOARD_VOL - CUT_AREA * 18
                  and b["boards"]["gp_b2"]["vol"] == BOARD_VOL
                  and b["boards"]["gp_b1"]["vol"] == BOARD_VOL,
                  {k: b["boards"][k]["vol"] for k in ("gp_b1", "gp_b2", "gp_b3")}),
             ], affects={"gp_b1", "gp_b2", "gp_b3"})

    # 3. Nested group reached from outside: g_inner=[b1, b2] nested inside g_outer=[b3, g_inner].
    nested = _stacked_three("gn", 4300, 0) + [
        {"id": "gn_gi", "type": "make_assembly", "targets": ["gn_b1", "gn_b2"], "new_id": "gn_inner"},
        {"id": "gn_go", "type": "make_assembly", "targets": ["gn_b3", "gn_b1", "gn_b2"], "new_id": "gn_outer"},
        on_rect("gn_r", "gn_b3", [0, 0, 1], [4340, 30, 54], [CUT_W, CUT_D]),
        {"id": "gn_cut", "type": "push_pull", "target": {"rect": "gn_r"}, "distance": -40,
         "reach": ["gn_b3", "gn_b2", "gn_b1"]},
    ]
    ctx.step("I103: nested group is reached from outside", FIX + nested, lambda st, _a, b: [
        ok(st, len(nested)),
        ("outer group holds all three boards including nested group",
         b["groups"].get("gn_outer") == ["gn_b1", "gn_b2", "gn_b3"]
         and b["groups"].get("gn_inner") == ["gn_b1", "gn_b2"], b["groups"]),
        ("40 mm cut from outside reaches nested group boards too",
         [b["boards"][k]["vol"] for k in ("gn_b3", "gn_b2", "gn_b1")]
         == [BOARD_VOL - CUT_AREA * 18, BOARD_VOL - CUT_AREA * 18, BOARD_VOL - CUT_AREA * 4],
         {k: b["boards"][k]["vol"] for k in ("gn_b1", "gn_b2", "gn_b3")}),
    ], affects={"gn_b1", "gn_b2", "gn_b3"})

    # 4. Selected boards in different groups: b3 (in g1) and b2 (in g2) are selected; b1 (in g3) is below them.
    #    A 40 mm cut meets all three, but reach=[b3, b2] cuts only b3 and b2 and leaves b1 untouched.
    sel_cross = _stacked_three("gs", 4600, 0) + [
        {"id": "gs_g1", "type": "make_assembly", "targets": ["gs_b3"], "new_id": "gs_grp1"},
        {"id": "gs_g2", "type": "make_assembly", "targets": ["gs_b2"], "new_id": "gs_grp2"},
        {"id": "gs_g3", "type": "make_assembly", "targets": ["gs_b1"], "new_id": "gs_grp3"},
        on_rect("gs_r", "gs_b3", [0, 0, 1], [4640, 30, 54], [CUT_W, CUT_D]),
        {"id": "gs_cut", "type": "push_pull", "target": {"rect": "gs_r"}, "distance": -40,
         "reach": ["gs_b3", "gs_b2"]},
    ]
    ctx.step("I103(a): two selected boards in different groups are both cut; third met isn't", FIX + sel_cross,
             lambda st, _a, b: [
                 ok(st, len(sel_cross)),
                 ("selected boards in different groups are cut; unselected third is untouched",
                  b["boards"]["gs_b3"]["vol"] == BOARD_VOL - CUT_AREA * 18
                  and b["boards"]["gs_b2"]["vol"] == BOARD_VOL - CUT_AREA * 18
                  and b["boards"]["gs_b1"]["vol"] == BOARD_VOL,
                  {k: b["boards"][k]["vol"] for k in ("gs_b1", "gs_b2", "gs_b3")}),
             ], affects={"gs_b1", "gs_b2", "gs_b3"})

    # 5. Loose linked leg (in no group): drawing a mortise on it changes its definition so its copy gets it (I103 3).
    loose_linked = _board("gl", "gl_leg1", (4900, 0, 0)) + [
        {"id": "gl_cp", "type": "move", "targets": ["gl_leg1"], "vector": [200, 0, 0], "copy": True,
         "new_ids": ["gl_leg2"]},
        on_rect("gl_mort", "gl_leg2", [0, 0, 1], [5140, 30, 18], [CUT_W, CUT_D]),
        {"id": "gl_cut", "type": "push_pull", "target": {"rect": "gl_mort"}, "distance": -10},
    ]
    ctx.step("I103(3): loose linked leg's mortise changes definition, reaching its copy", FIX + loose_linked,
             lambda st, _a, b: [
                 ok(st, len(loose_linked)),
                 ("both loose linked legs share the mortise",
                  b["boards"]["gl_leg1"]["vol"] == BOARD_VOL - CUT_AREA * 10
                  and b["boards"]["gl_leg2"]["vol"] == BOARD_VOL - CUT_AREA * 10,
                  {k: b["boards"][k]["vol"] for k in ("gl_leg1", "gl_leg2")}),
             ], affects={"gl_leg1", "gl_leg2"})

    # 6. Ungroup keeps linked copies linked (I103 4), and from outside a copied group the work lands on
    #    that one instance only (A52).
    copied_grp = (
        _board("gu1", "gu_a", (5300, 0, 0)) + _board("gu2", "gu_b", (5300, 0, T))
        + [{"id": "gu_g", "type": "make_assembly", "targets": ["gu_a", "gu_b"], "new_id": "gu_g1"},
           {"id": "gu_cp", "type": "move", "targets": ["gu_a", "gu_b"], "selection": True, "copy": True,
            "vector": [200, 0, 0], "groups": {"gu_g1": ["gu_g2"]}, "new_ids": ["gu_a2", "gu_b2"]}]
    )
    outside_copy = copied_grp + [
        on_rect("gu_r", "gu_b2", [0, 0, 1], [5540, 30, 36], [CUT_W, CUT_D]),
        {"id": "gu_cut", "type": "push_pull", "target": {"rect": "gu_r"}, "distance": -30,
         "outside": True, "reach": ["gu_a2", "gu_b2"]},
    ]
    ctx.step("A52: outside cut on a copied group lands on that one instance only", FIX + outside_copy,
             lambda st, _a, b: [
                 ok(st, len(outside_copy)),
                 ("copied group boards are cut; original group is untouched",
                  b["boards"]["gu_b2"]["vol"] == BOARD_VOL - CUT_AREA * 18
                  and b["boards"]["gu_a2"]["vol"] == BOARD_VOL - CUT_AREA * 12
                  and b["boards"]["gu_b"]["vol"] == BOARD_VOL
                  and b["boards"]["gu_a"]["vol"] == BOARD_VOL,
                  {k: b["boards"][k]["vol"] for k in ("gu_a", "gu_b", "gu_a2", "gu_b2")}),
             ], affects={"gu_a", "gu_b", "gu_a2", "gu_b2"})

    ungroup_linked = copied_grp + [
        {"id": "gu_ug", "type": "ungroup", "targets": ["gu_a2", "gu_b2"]},
        on_rect("gu_ur", "gu_a2", [0, 0, 1], [5540, 30, 18], [CUT_W, CUT_D]),
        {"id": "gu_ucut", "type": "push_pull", "target": {"rect": "gu_ur"}, "distance": -10},
    ]
    ctx.step("I103(4): ungroup keeps linked copies linked", FIX + ungroup_linked, lambda st, _a, b: [
        ok(st, len(ungroup_linked)),
        ("copied group is dissolved", "gu_g2" not in b["groups"], b["groups"]),
        ("ungrouped copy still shares definition with original",
         m().definition(m().body("gu_a2")) == m().definition(m().body("gu_a"))
         and b["boards"]["gu_a2"]["vol"] == BOARD_VOL - CUT_AREA * 10
         and b["boards"]["gu_a"]["vol"] == BOARD_VOL - CUT_AREA * 10,
         {k: b["boards"][k]["vol"] for k in ("gu_a", "gu_a2")}),
    ], affects={"gu_a", "gu_b", "gu_a2", "gu_b2"})

    # 7. Option pull of a separate piece is grouped with its board (I103 6, tentative).
    opt_pull = _board("go", "go_base", (5700, 0, 0)) + [
        on_rect("go_prof", "go_base", [0, 0, 1], [5720, 20, 18], [30, 25]),
        {"id": "go_pull", "type": "new_board", "target": {"rect": "go_prof"}, "distance": 20,
         "body": "go_piece", "group": "go_grp", "share_piece": True},
    ]
    ctx.step("I103(6): Option pull of a separate piece is grouped with its board", FIX + opt_pull, lambda st, _a, b: [
        ok(st, len(opt_pull)),
        ("board and separate piece share one group",
         b["groups"].get("go_grp") == ["go_base", "go_piece"], b["groups"]),
        ("both keep their own volumes",
         b["boards"]["go_base"]["vol"] == BOARD_VOL and b["boards"]["go_piece"]["vol"] == 30 * 25 * 20,
         b["boards"]),
    ], affects={"go_base", "go_piece"})

    # 8. Reopen: reach is saved in the journal, so reopening and replaying cuts the same boards.
    reopen_path = Path(ctx.TESTDIR) / "groups-reopen.FCStd"
    with closing(Session(str(reopen_path), fresh=True)) as s1:
        s1.sync(cut_all)
        s1.save()
        before_vols = {k: round(s1.model.world_shape(s1.model.body(k)).Volume, 3)
                       for k in ("gp_b1", "gp_b2", "gp_b3")}
    with closing(Session(str(reopen_path))) as s2:
        saved_ops = [e["op"] for e in s2.applied]
        reopened_vols = {k: round(s2.model.world_shape(s2.model.body(k)).Volume, 3)
                         for k in ("gp_b1", "gp_b2", "gp_b3")}
    replay_path = Path(ctx.TESTDIR) / "groups-replay.FCStd"
    with closing(Session(str(replay_path), fresh=True)) as s3:
        s3.sync(saved_ops)
        replayed_vols = {k: round(s3.model.world_shape(s3.model.body(k)).Volume, 3)
                         for k in ("gp_b1", "gp_b2", "gp_b3")}
    ctx.check("I103: reach is in the saved journal and reopen/replay cuts the same three boards",
              any(op.get("id") == "gp_cut_all" and op.get("reach") == ["gp_b1", "gp_b2", "gp_b3"] for op in saved_ops)
              and reopened_vols == before_vols and replayed_vols == before_vols,
              (before_vols, reopened_vols, replayed_vols))

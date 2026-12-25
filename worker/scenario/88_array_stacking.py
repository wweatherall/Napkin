"""A52/A53/A56/A57: outside features stack over a native row, inside features edit its definition."""
from contextlib import closing
from pathlib import Path
from shutil import copyfile
import sys

from scenario.context import on_rect, snap
from session import Session, read_journal
from test_link import board_ops

requires = ()


def apply(session, ops):
    session.sync(ops)
    failures = [status for status in session.status() if status["status"] != "ok"]
    if failures:
        raise AssertionError(failures)
    return snap(session)["boards"]


def run(ctx):
    _linear(ctx)
    _row_station_exports(ctx)
    _component_row(ctx)
    _historical(ctx)


def _linear(ctx):
    path = Path(ctx.TESTDIR) / "array-stacking.FCStd"
    original = board_ops(100) + [
        dict(id="row", type="move", targets=["b1"], copy=True, count=3,
             vector=[400, 0, 0], new_ids=["b2", "b3", "b4"]),
    ]
    separate = original + [
        on_rect("piece_profile", "b2", [0, 0, 1], [440, 40, 18], [20, 20]),
        dict(id="piece", type="new_board", target={"rect": "piece_profile"},
             body="piece", distance=12, outside=True),
    ]
    joined = separate + [
        on_rect("join_profile", "b2", [0, 0, 1], [480, 40, 18], [20, 20]),
        dict(id="join", type="push_pull", target={"rect": "join_profile"}, distance=12, outside=True),
    ]
    outside = joined + [
        on_rect("outer_profile", "b3", [0, 0, 1], [840, 40, 18], [20, 20]),
        dict(id="outer", type="push_pull", target={"rect": "outer_profile"}, distance=-18, through=True, outside=True),
    ]
    moved = outside + [dict(id="translate", type="move", targets=["b1"], vector=[20, 30, 10])]
    inside = moved + [
        on_rect("inner_profile", "b1", [0, 0, 1], [90, 100, 28], [10, 10]),
        dict(id="inner", type="push_pull", target={"rect": "inner_profile"}, distance=-18, through=True),
    ]

    with closing(Session(str(path), fresh=True)) as s:
        flat = apply(s, original)
        added = apply(s, separate)
        ctx.check("outside Option adds exactly one solid at the second station",
                  set(added) - set(flat) == {"piece"} and added["piece"]["box"] == (440, 40, 18, 460, 60, 30),
                  added.get("piece"))
        fused = apply(s, joined)
        ctx.check("outside joined pull adds material only to the second station",
                  len(fused) == 5 and fused["b2"]["vol"] == flat["b2"]["vol"] + 4800
                  and all(fused[b]["vol"] == flat[b]["vol"] for b in ("b1", "b3", "b4")), fused)
        cut = apply(s, outside)
        row = s.model.body("b3").arr
        host = s.model.linear_host_body(row)
        tip = host.Tip
        ctx.check("outside Pocket and Pad follow the LinearPattern in its Body",
                  tip.TypeId == "PartDesign::Pocket" and tip.BaseFeature.TypeId == "PartDesign::Pad"
                  and tip.BaseFeature.BaseFeature == row and len(tip.Shape.Solids) == 4
                  and s.model.outside_tip(row) is None, tip.Name)
        ctx.check("outside hole removes material only from the third station",
                  cut["b3"]["vol"] == fused["b3"]["vol"] - 7200
                  and all(cut[b]["vol"] == fused[b]["vol"] for b in ("b1", "b2", "b4")), cut)
        with ctx.affects("b2", "b3", "b4", "piece"):
            translated = apply(s, moved)
        ctx.check("moving the row translates the outside piece and cut profile",
                  translated["piece"]["box"] == (460, 70, 28, 480, 90, 40)
                  and s.model._native_world_shape(tip.Profile[0]).BoundBox.XMin == 860, translated)
        with ctx.affects("b2", "b3", "b4"):
            both = apply(s, inside)
        ctx.check("inside hole applies to every station below the unchanged outside hole",
                  all(both[b]["vol"] == translated[b]["vol"] - 1800 for b in ("b1", "b2", "b3", "b4"))
                  and s.model._native_world_shape(tip.Profile[0]).BoundBox.XMin == 860, both)
        s.save()

    with closing(Session(str(path))) as s:
        ctx.check("native outside and inside features survive reopening", snap(s)["boards"] == both)
    with closing(Session(str(path.with_name("vertical-single-board-row.FCStd")), fresh=True)) as s:
        vertical = [*original[:-1], dict(original[-1], vector=[0, 0, 60])]
        bore = [
            on_rect("long_profile", "b2", [0, 0, 1], [25, 25, 78], [10, 10]),
            dict(id="long_cut", type="push_pull", target={"rect": "long_profile"}, distance=-95, outside=True),
        ]
        with ctx.affects("b2"):
            scoped = apply(s, vertical + bore)
        ctx.check("an overlong native outside Pocket stops at the picked board in a LinearPattern",
                  all(scoped[bid]["vol"] == volume for bid, volume in
                      (("b1", 180000), ("b2", 178200), ("b3", 180000), ("b4", 180000)))
                  and s.model.linear_host_body(s.model.body("b2").arr).Tip.TypeId == "PartDesign::Pocket", scoped)
    with closing(Session(str(path.with_name("array-stacking-undo.FCStd")), fresh=True)) as s:
        apply(s, outside)
        undone = apply(s, outside[:-1])
        ctx.check("undo of the outside hole restores the joined row in one action",
                  undone["b3"]["vol"] == fused["b3"]["vol"]
                  and s.model.linear_host_body(s.model.body("b3").arr).Tip.TypeId == "PartDesign::Pad", undone)
        apply(s, separate)
        undone = apply(s, separate[:-1])
        ctx.check("undo of the separate outside pull removes its one Body", "piece" not in undone)
        ctx.check("undo of the last outside feature makes the native row visible again",
                  s.model.linear_host_body(s.model.body("b1").arr).Visibility)

    with closing(Session(str(path.with_name("array-stacking-growing.FCStd")), fresh=True)) as s:
        isolated = original + outside[-2:]
        apply(s, isolated)
        host = s.model.linear_host_body(s.model.body("b3").arr)
        feature_types = [obj.TypeId for obj in host.Group if obj.TypeId.startswith("PartDesign::")]
        ctx.check("A57 leaves one Body with Pad, LinearPattern, Pocket after the outside cut",
                  sum(obj.TypeId == "PartDesign::Body" for obj in s.doc.Objects) == 1
                  and feature_types == ["PartDesign::Pad", "PartDesign::LinearPattern", "PartDesign::Pocket"],
                  feature_types)
        moved_station = isolated + [
            dict(id="offset_station", type="move", targets=["b4"], detach=True, vector=[0, 150, 0]),
        ]
        apply(s, moved_station)
        row = s.model.body("b3").arr
        tool = s.model.outside_tip(row).Tool
        row.Base.Tip.Length = 23
        s.doc.recompute()
        grown = snap(s)["boards"]
        ctx.check("a native through-cut follows a thicker stock after LinearPattern converts to Point",
                  s.model.is_point_row(row) and tool.LengthRev.Value == 5
                  and grown["b3"]["vol"] == 9600 * 23 and grown["b1"]["vol"] == 10000 * 23, grown)

    with closing(Session(str(path.with_name("array-stacking-floor.FCStd")), fresh=True)) as s:
        apply(s, original + [
            on_rect("floor_profile", "b3", [0, 0, 1], [870, 20, 18], [20, 30]),
            dict(id="floor", type="push_pull", target={"rect": "floor_profile"}, distance=-6, outside=True),
            on_rect("tie_profile", "b3", [0, 0, 1], [850, 25, 18], [25, 20]),
            dict(id="tie", type="push_pull", target={"rect": "tie_profile"}, distance=-6, outside=True,
                 to_face={"normal": [0, 0, 1], "point": [872, 30, 12]}),
        ])
        tip = s.model.linear_host_body(s.model.body("b3").arr).Tip
        tip.BaseFeature.Length = 8
        s.doc.recompute()
        ctx.check("an outside Pocket snapped to another outside Pocket follows its depth",
                  tip.Length.Value == 8, tip.Length.Value)

    with closing(Session(str(path.with_name("array-stacking-unique.FCStd")), fresh=True)) as s:
        cut = apply(s, original + outside[-2:])
        unique = apply(s, original + outside[-2:] + [
            dict(id="unique_cut_copy", type="make_unique", targets=["b3"]),
        ])
        body = s.model.body("b3")
        ctx.check("Make Unique preserves the picked station's outside cut in its own Body",
                  body.TypeId == "PartDesign::Body" and body.Tip.TypeId == "PartDesign::Pocket"
                  and unique["b3"]["vol"] == cut["b3"]["vol"] and unique["b3"]["box"] == cut["b3"]["box"],
                  unique["b3"])

    with closing(Session(str(path.with_name("array-stacking-inline.FCStd")), fresh=True)) as s:
        inline = board_ops(100) + [
            dict(id="up", type="move", targets=["b1"], copy=True, count=3,
                 vector=[0, 0, 50], new_ids=["b2", "b3", "b4"]),
            on_rect("inline_profile", "b3", [0, 0, 1], [40, 40, 118], [20, 20]),
            dict(id="inline", type="push_pull", target={"rect": "inline_profile"},
                 distance=-18, through=True, outside=True),
        ]
        volumes = {bid: board["vol"] for bid, board in apply(s, inline).items()}
        ctx.check("outside native through Pocket stops at the picked station in an inline row",
                  volumes == dict(b1=180000, b2=180000, b3=172800, b4=180000), volumes)


def _component_row(ctx):
    path = Path(ctx.TESTDIR) / "component-stacking.FCStd"
    base = board_ops(100) + [
        on_rect("other_profile", "b1", [0, 0, 1], [20, 20, 18], [20, 20]),
        dict(id="other", type="new_board", target={"rect": "other_profile"}, body="other", group="group", distance=5),
    ]
    with closing(Session(str(path), fresh=True)) as s:
        component = apply(s, base + [
            on_rect("comp_profile", "b1", [0, 0, 1], [60, 60, 18], [10, 10]),
            dict(id="comp_cut", type="push_pull", target={"rect": "comp_profile"}, distance=-18, through=True, outside=True),
            dict(id="comp_move", type="move", targets=["group"], vector=[20, 30, 0]),
        ])
        ctx.check("an outside component cut follows its assembly pose",
                  component["b1"]["vol"] == 178200 and component["b1"]["box"][:2] == (20, 30)
                  and component["other"]["vol"] == 2000
                  and s.model.outside_tip(s.model.assemblies()["group"]).Tool.Shape.BoundBox.XMin == 80, component)
        row_ops = base + [
            dict(id="row", type="move", targets=["b1", "other"], selection=True, copy=True,
                 vector=[150, 0, 0], count=2, groups={"group": ["group2", "group3"]},
                 new_ids=["b2", "b3", "other2", "other3"]),
            on_rect("row_profile", "b2", [0, 0, 1], [210, 60, 18], [10, 10]),
            dict(id="row_cut", type="push_pull", target={"rect": "row_profile"}, distance=-18, through=True, outside=True),
        ]
        outside = apply(s, row_ops)
        ctx.check("a Draft component row cuts one board at one station",
                  outside["b2"]["vol"] == 178200
                  and all(outside[b]["vol"] == 180000 for b in ("b1", "b3"))
                  and all(outside[b]["vol"] == 2000 for b in ("other", "other2", "other3")), outside)
        through_component = [
            on_rect("stacked_profile", "other2", [0, 0, 1], [175, 25, 23], [10, 10]),
            dict(id="stacked_cut", type="push_pull", target={"rect": "stacked_profile"}, distance=-12,
                 reach=["other2", "b2"]),
        ]
        with ctx.affects("b1", "b2", "b3", "other", "other2", "other3"):
            once = apply(s, row_ops + [through_component[0], dict(through_component[1], outside=True)])
            shared = apply(s, row_ops + through_component)
            apply(s, row_ops)
        ctx.check("a cut from outside reaches both boards at the picked component station once",
                  all(once[bid]["vol"] == outside[bid]["vol"] - delta
                      for bid, delta in (("b1", 0), ("b2", 700), ("b3", 0), ("other", 0), ("other2", 500), ("other3", 0))),
                  once)
        ctx.check("entering a repeated component shares the two Pockets at every station",
                  all(shared[bid]["vol"] == outside[bid]["vol"] - delta
                      for bid, delta in (("b1", 700), ("b2", 700), ("b3", 700),
                                         ("other", 500), ("other2", 500), ("other3", 500))),
                  shared)
        vertical = dict(row_ops[len(base)], vector=[0, 0, 60])
        long_bore = [
            on_rect("long_profile", "other2", [0, 0, 1], [25, 25, 83], [10, 10]),
            dict(id="long_cut", type="push_pull", target={"rect": "long_profile"}, distance=-95,
                 outside=True, reach=["other2", "b2"]),
        ]
        for count in (1, 2):
            if count == 1:
                repeat = dict(vertical, count=1, groups={"group": ["group2"]}, new_ids=["b2", "other2"])
            else:
                repeat = vertical
            with ctx.affects("b1", "b2", "other", "other2"):
                scoped = apply(s, base + [repeat] + long_bore)
            ctx.check(f"long outside cut at a repeated component stays at the picked station ({count} copies)",
                      all(scoped[bid]["vol"] == volume for bid, volume in
                          (("b1", 180000), ("other", 2000), ("b2", 178200), ("other2", 1500))),
                      scoped)
        crowded = dict(vertical, vector=[0, 0, 20])
        crowded_bore = on_rect("crowded_profile", "other2", [0, 0, 1], [25, 25, 43], [10, 10])
        crowded_ops = base + [crowded, crowded_bore]
        before = apply(s, crowded_ops)
        s.sync(crowded_ops + [dict(long_bore[-1], target={"rect": "crowded_profile"})])
        ctx.check("a cutter that still overlaps another station is rejected without changing the row",
                  s.status()[-1]["status"] == "failed" and "overlaps another component" in s.status()[-1]["message"]
                  and snap(s)["boards"] == before, s.status()[-1])
        apply(s, row_ops)
        inside_ops = row_ops + [
            on_rect("shared_profile", "b1", [0, 0, 1], [80, 80, 18], [10, 10]),
            dict(id="inside_cut", type="push_pull", target={"rect": "shared_profile"}, distance=-18, through=True),
        ]
        with ctx.affects("b2", "b3"):
            inside = apply(s, inside_ops)
        ctx.check("Draft component row reevaluates its outside cut over the edited definition",
                  all(inside[b]["vol"] == outside[b]["vol"] - 1800 for b in ("b1", "b2", "b3")), inside)
        with ctx.affects("other3"):
            point = apply(s, inside_ops + [
                dict(id="station_move", type="move", targets=["b3", "other3"], detach=True, vector=[0, 125, 0]),
            ])
        row = s.model.body("b2").arr
        ctx.check("Ortho to Point conversion keeps the outside cut in its row frame",
                  s.model.is_point_row(row) and point["b2"]["vol"] == inside["b2"]["vol"]
                  and point["b3"]["box"][1] == inside["b3"]["box"][1] + 125, point)


def _historical(ctx):
    original = Path(__file__).resolve().parents[2] / "04_Napkin_Drawings" / "morror array holes.FCStd"
    saved = Path(ctx.TESTDIR) / "morror-array-holes-legacy.FCStd"
    copyfile(original, saved)
    tools_dir = str(Path(__file__).resolve().parents[2] / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    import stamp_format
    st, detail = stamp_format.stamp_file(saved, keep_backup=False)
    ctx.check("historical copy stamps to current format (or already is)", st in ("stamped", "current"), detail)
    journal = read_journal(str(saved))
    pull = next(op for op in journal["ops"] if op.get("share_piece"))

    def repeated_pieces(session):
        boards = session.model.bodies().values()
        source = session.model.definition(session.model.body(pull["body"]))
        return sorted((obj.BodyId, round(session.model.world_shape(obj).Volume, 3))
                      for obj in boards if session.model.definition(obj) == source)

    with closing(Session(str(saved))) as s:
        opened = repeated_pieces(s)
        move = next(op for op in journal["ops"] if op.get("copy"))
        ctx.check("William's saved model opens with the circle at every saved station",
                  len(opened) == move["count"] + 1 == 7, opened)
    with closing(Session(str(saved), fresh=True)) as s:
        with ctx.affects(*(bid for bid, _ in opened)):
            apply(s, journal["ops"])
        rebuilt = repeated_pieces(s)
        ctx.check("replaying the historic share_piece operation retains the same seven circles",
                  rebuilt == opened, rebuilt)
        move_index = next(i for i, op in enumerate(journal["ops"]) if op.get("copy"))
        extended = list(journal["ops"])
        move = extended[move_index]
        extended[move_index] = dict(move, count=7, new_ids=move["new_ids"] + ["legacy-eighth"])
        extra_piece = s.model.linked_pull_id("piece", pull["body"], "legacy-eighth")
        with ctx.affects(extra_piece):
            apply(s, extended)
        copies = repeated_pieces(s)
        ctx.check("the historic pull repeats its circle across an eight-station row",
                  len(copies) == 8 and {volume for _, volume in copies} == {opened[0][1]}, copies)


def _row_station_exports(ctx):
    """H330: each station of a /3 row reports one board's volume, box, and size, before and after an outside cut."""
    path = Path(ctx.TESTDIR) / "array-station-exports.FCStd"
    outdir = Path(ctx.TESTDIR) / "array-station-out"

    def exported(session):
        bodies, _ = session.export(str(outdir), write_boards=False)
        return {b["id"]: b for b in bodies}

    row_ops = board_ops(100) + [
        dict(id="row_x", type="move", targets=["b1"], copy=True, divide=True, count=3,
             vector=[600, 0, 0], new_ids=["b2", "b3", "b4"]),
        dict(id="row_y", type="move", targets=["b1"], copy=True, divide=True, count=3,
             vector=[0, 600, 0], new_ids=["y2", "y3", "y4"]),
    ]
    cut_ops = row_ops + [
        on_rect("cut_profile", "b3", [0, 0, 1], [440, 40, 18], [20, 20]),
        dict(id="cut_b3", type="push_pull", target={"rect": "cut_profile"}, distance=-18, through=True, outside=True),
    ]
    with closing(Session(str(path), fresh=True)) as s:
        apply(s, row_ops)
        ex = exported(s)
        ctx.check("a /3 row's stations each report one board's volume, box, and size (including copies of pattern-host)",
                  all(ex[b]["volume_mm3"] == 180000.0 and ex[b]["size"] == [18.0, 100.0, 100.0]
                      for b in ("b1", "b2", "b3", "b4", "y2", "y3", "y4"))
                  and [ex[b]["world_bbox"] for b in ("b1", "b2", "b3", "b4")]
                  == [[200.0 * i, 0.0, 0.0, 200.0 * i + 100.0, 100.0, 18.0] for i in range(4)]
                  and [ex[b]["world_bbox"] for b in ("y2", "y3", "y4")]
                  == [[0.0, 200.0 * i, 0.0, 100.0, 200.0 * i + 100.0, 18.0] for i in range(1, 4)], ex)
        apply(s, cut_ops)
        ex_cut = exported(s)
        ctx.check("after an outside cut only the cut station's volume drops and all stations keep one board's box/size",
                  ex_cut["b3"]["volume_mm3"] == 172800.0
                  and all(ex_cut[b]["volume_mm3"] == 180000.0 for b in ("b1", "b2", "b4", "y2", "y3", "y4"))
                  and all(ex_cut[b]["size"] == [18.0, 100.0, 100.0]
                          for b in ("b1", "b2", "b3", "b4", "y2", "y3", "y4")), ex_cut)
        apply(s, cut_ops + [dict(id="detach_b4", type="move", targets=["b4"], detach=True, vector=[0, 50, 0])])
        ex_pt = exported(s)
        ctx.check("after LinearPattern converts to Draft Point each station still reports its own volume and box",
                  ex_pt["b3"]["volume_mm3"] == 172800.0
                  and all(ex_pt[b]["volume_mm3"] == 180000.0 for b in ("b1", "b2", "b4"))
                  and ex_pt["b4"]["world_bbox"] == [600.0, 50.0, 0.0, 700.0, 150.0, 18.0], ex_pt)

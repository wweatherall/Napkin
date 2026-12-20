"""I95: a native Solid Tools action preserves input features, board IDs, and undo."""
from contextlib import closing
from pathlib import Path

from scenario.context import ok, on_rect, snap
from session import Session

requires = ()


def cube(bid, x, y=3000):
    profile = f"{bid}_rect"
    return [
        dict(id=profile, type="rect", plane={"origin": [x, y, 0], "normal": [0, 0, 1]}, size=[100, 100]),
        dict(id=f"{bid}_pad", type="new_board", target={"rect": profile}, distance=100, body=bid),
    ]


def solid(kind, *boards, **fields):
    return dict(id="solid_feature", type="solid", kind=kind, targets=list(boards), **fields)


def volumes(model):
    return {bid: board["vol"] for bid, board in model["boards"].items() if bid.startswith("solid_")}


def run(ctx):
    a, b, c = "solid_a", "solid_b", "solid_c"
    two = cube(a, 3000) + cube(b, 3050)
    cases = {
        "union": ({a: 1_500_000}, "PartDesign::Boolean"),
        "subtract": ({b: 500_000}, "PartDesign::Boolean"),
        "intersect": ({a: 500_000}, "PartDesign::Boolean"),
        "trim": ({a: 1_000_000, b: 500_000}, "Part::Cut"),
    }
    for kind, (expected, native_type) in cases.items():
        def check(st, before, after):
            features = [obj for obj in ctx.S.doc.Objects if getattr(obj, "SSOp", "") == "solid_feature"]
            cutter = ctx.S.model.bodies().get(a)
            return [
                ok(st, 5),
                (f"{kind} preserves exactly the expected board IDs and volumes", volumes(after) == expected, volumes(after)),
                (f"{kind} uses one editable native {native_type}", [obj.TypeId for obj in features] == [native_type],
                 [obj.TypeId for obj in features]),
                (f"{kind} leaves only the visible result or kept cutter", cutter is None or cutter.Visibility, cutter),
            ]
        ctx.step(f"solid tools: {kind} of overlapping 100 mm cubes", ctx.FIX + two + [solid(kind, a, b)], check)

    apart = cube(a, 3000) + cube(b, 3200)
    ctx.step("solid tools: disjoint Union groups the editable boards", ctx.FIX + apart + [solid("union", a, b)],
             lambda st, before, after: [
                 ok(st, 5),
                 ("both boards keep their volume and ID", volumes(after) == {a: 1_000_000, b: 1_000_000}, volumes(after)),
                 ("both boards are in an App::Part component",
                  ctx.S.model.assembly_of(ctx.S.model.body(a)) == ctx.S.model.assembly_of(ctx.S.model.body(b))
                  and ctx.S.model.assembly_of(ctx.S.model.body(a)).TypeId == "App::Part", after["boards"].get(a)),
             ])
    nested = apart + cube(c, 3600) + [
        dict(solid("union", a, b), id="solid_inner"),
        solid("union", a, b, c),
    ]

    def grouped(st, before, after):
        assemblies = ctx.S.model.assemblies()
        outer, inner = assemblies.get("solid_feature"), assemblies.get("solid_inner")
        return [ok(st, 8), (
            "the outer component contains the original component and the loose board",
            outer is not None and inner in outer.Group and ctx.S.model.body(c) in outer.Group, st[-1]
        )]

    ctx.step("solid tools: disjoint groups nest without flattening the existing component", ctx.FIX + nested, grouped)
    wall = [dict(id="solid_s_rect", type="rect", plane={"origin": [3040, 2900, 0], "normal": [0, 0, 1]}, size=[20, 300]),
            dict(id="solid_s_pad", type="new_board", target={"rect": "solid_s_rect"}, distance=100, body="solid_s")]
    ctx.step("solid tools: a Trim that would split a board names it", ctx.FIX + cube(a, 3000) + wall + [solid("trim", "solid_s", a)],
             lambda st, before, after: [
                 ("refusal names the board that would split",
                  st[-1]["status"] == "failed" and "split" in st[-1]["message"] and ctx.S.model.body(a).Label in st[-1]["message"], st[-1]),
                 ("the board is untouched", volumes(after).get(a) == 1_000_000, volumes(after)),
             ])
    ctx.step("solid tools: a Trim by a board that doesn't reach is refused", ctx.FIX + two[:2] + cube(c, 3600) + [solid("trim", c, a)],
             lambda st, before, after: [
                 ("refusal says there is nothing to cut", st[-1]["status"] == "failed" and "nothing to cut" in st[-1]["message"], st[-1]),
             ])
    ctx.step("solid tools: empty Intersect is refused", ctx.FIX + apart + [solid("intersect", a, b)],
             lambda st, before, after: [
                 ("refusal says why", st[-1]["status"] == "failed" and "no solid overlap" in st[-1]["message"], st[-1]),
                 ("both inputs survive", volumes(after) == {a: 1_000_000, b: 1_000_000}, volumes(after)),
                 ("no Boolean is left behind", not any(getattr(o, "SSOp", "") == "solid_feature" for o in ctx.S.doc.Objects), st[-1]),
             ])
    ctx.step("solid tools: cutting away the whole board is refused", ctx.FIX + cube(a, 3000) + cube(b, 3000) + [
        solid("subtract", a, b)], lambda st, before, after: [
            ("refusal says why", st[-1]["status"] == "failed" and "valid solid" in st[-1]["message"], st[-1]),
            ("both inputs survive", volumes(after) == {a: 1_000_000, b: 1_000_000}, volumes(after)),
        ])
    multi = cube(a, 3000) + cube(b, 3050, 2950) + cube(c, 3050, 3030)
    ctx.step("solid tools: one Cut carves two overlapping receivers independently",
             ctx.FIX + multi + [solid("subtract", a, b, c)], lambda st, before, after: [
                 ok(st, 7),
                 ("both board IDs keep their own carved geometry", volumes(after) == {b: 750_000, c: 650_000}, volumes(after)),
                 ("one Cut handles both boards", sum(getattr(o, "SSOp", "") == "solid_feature" and o.TypeId == "Part::Cut"
                  for o in ctx.S.doc.Objects) == 1, st[-1]),
             ])
    _native_history(ctx, two, a, b)
    _row_scopes(ctx, a, b, c)
    _time_ten_boards(ctx)


def _native_history(ctx, setup, a, b):
    path = Path(ctx.TESTDIR) / "solid-tools.FCStd"
    with closing(Session(str(path), fresh=True)) as s:
        s.sync(setup)
        initial = snap(s)["boards"]
        painted = [
            dict(id="solid_paint", type="set_material", targets=[a], material="white oak"),
            dict(id="solid_grain", type="turn_grain", targets=[a]),
        ]
        s.sync(setup + painted)
        grain = s.model.grain_world(s.model.body(a))
        steps = setup + painted + [solid("union", a, b)]
        s.sync(steps)
        first = s.model.body(a)
        ctx.check("Union keeps the first board's material and grain", first.SSMaterial == "white oak"
                  and s.model.grain_world(first) == grain)
        s.sync(setup)
        ctx.check("undo restores both original cube shapes and native tips", snap(s)["boards"] == initial,
                  snap(s)["boards"])
        s.sync(steps)
        s.save()
    with closing(Session(str(path))) as s:
        result = s.model.body(a).Tip
        operand = result.Group[0].LinkedObject
        prior = operand.Tip
        prior.Length = 50
        s.doc.recompute()
        ctx.check("reopened FreeCAD Boolean follows a native edit of the hidden cutter's Pad",
                  volumes(snap(s)) == {a: 1_250_000} and result.TypeId == "PartDesign::Boolean", volumes(snap(s)))


def _row_scopes(ctx, a, b, c):
    with closing(Session("")) as s:
        row = cube(a, 3000) + cube(b, 3050) + [
            dict(id="solid_row", type="move", targets=[b], vector=[0, 150, 0], copy=True, count=2,
                 new_ids=[c, "solid_d"]),
        ]
        cut = row + [solid("trim", a, b)]
        s.sync(cut)
        ctx.check("outside Trim cuts one station and keeps the rest and cutter",
                  volumes(snap(s)) == {a: 1_000_000, b: 500_000, c: 1_000_000, "solid_d": 1_000_000}, s.status()[-1])
        holder = s.model.outside_scope(s.model.body(b))
        tip = s.model.outside_tip(holder)
        ctx.check("outside Trim is one Part Cut over the native row", tip is not None and tip.TypeId == "Part::Cut")
        with ctx.affects(c, "solid_d"):
            s.sync(cut + [dict(id="solid_translate", type="move", targets=[b], vector=[200, 0, 0])])
        state = snap(s)
        ctx.check("outside solid feature translates in the row's frame", state["boards"][b]["box"][0] == 3300
                  and volumes(state)[b] == 500_000 and volumes(state)[a] == 1_000_000, state["boards"][b])

        with ctx.affects(b, "solid_d"):
            s.sync(cut + [dict(id="solid_offset_station", type="move", targets=[c],
                               vector=[0, 0, 40], detach=True)])
        state = snap(s)
        ctx.check("outside Trim survives converting a LinearPattern to a Point row",
                  s.model.is_point_row(s.model.outside_scope(s.model.body(b)))
                  and volumes(state)[b] == 500_000 and state["boards"][c]["box"][2] == 40, s.status()[-1])

        s.sync(row + [solid("subtract", b, a)])
        state = snap(s)
        ctx.check("using one row station as a cutter keeps the other stations live",
                  volumes(state) == {a: 500_000, c: 1_000_000, "solid_d": 1_000_000}
                  and s.model.is_point_row(s.model.body(c).arr), s.status()[-1])

        piece = cube(a, 3000) + [
            on_rect("solid_other_rect", a, [0, 0, 1], [3025, 3025, 100], [100, 100]),
            dict(id="solid_other_pad", type="new_board", target={"rect": "solid_other_rect"},
                 body=b, group="solid_component", distance=100),
            dict(id="solid_overlap", type="move", targets=[b], vector=[0, 0, -50]),
        ]
        copy = dict(id="solid_component_row", type="move", targets=[a, b], selection=True, copy=True,
                    count=1, vector=[300, 0, 0], groups={"solid_component": ["solid_copy"]}, new_ids=[c, "solid_d"])
        s.sync(piece + [copy, solid("union", c, "solid_d", inside=True)])
        ctx.check("inside Union edits both linked component instances after a single copy",
                  volumes(snap(s)) == {a: 1_718_750, c: 1_718_750}, s.status()[-1])

        repeated = dict(copy, count=2, groups={"solid_component": ["solid_copy", "solid_repeat"]},
                        new_ids=[c, "solid_e", "solid_d", "solid_f"])
        s.sync(piece + [repeated, solid("union", c, "solid_d", inside=True)])
        ctx.check("inside Union edits the shared component at every station",
                  volumes(snap(s)) == {a: 1_718_750, c: 1_718_750, "solid_e": 1_718_750}, s.status()[-1])
        board = s.model.body(c)
        result = s.model.definition(board)
        upstream = result.BaseFeature
        ctx.check("inside Union uses one Part MultiFuse in the component definition",
                  upstream is not None and upstream.TypeId == "Part::MultiFuse"
                  and result.getParentGeoFeatureGroup() == board.arr.Base, upstream)

        mirrored = cube(a, 3000) + [
            dict(id="solid_mirror", type="mirror", targets=[a],
                 plane={"point": [3150, 0, 0], "normal": [1, 0, 0]}, new_ids=["solid_m"]),
        ] + cube(c, 3250) + [solid("trim", c, "solid_m")]
        s.sync(mirrored)
        ctx.check("trimming a mirrored board exports cleanly without walking Mirroring.Base",
                  volumes(snap(s)) == {a: 1_000_000, c: 1_000_000, "solid_m": 500_000}, s.status()[-1])

        # H685: a board fitted to a mirrored board, pushed into it, then Trim cuts the mirror's source.
        # The cut gives the source a new definition; the fit's remembered plane must follow it.
        rail = [
            dict(id="solid_rail_rect", type="rect", plane={"origin": [2900, 3040, 40], "normal": [1, 0, 0]}, size=[20, 20]),
            dict(id="solid_rail_pad", type="new_board", target={"rect": "solid_rail_rect"}, distance=100, body="solid_rail"),
            dict(id="solid_rail_fit", type="fit", body="solid_rail", axis=2, fit_mode=0, reverse=False,
                 face={"normal": [-1, 0, 0], "point": [3000, 3050, 50]}, target_body=a),
            dict(id="solid_rail_pull", type="push_pull", distance=40,
                 target={"face": {"body": "solid_rail", "normal": [1, 0, 0], "point": [3000, 3050, 50]}}),
        ]
        s.sync(cube(a, 3000) + [
            dict(id="solid_mirror", type="mirror", targets=[a],
                 plane={"point": [3150, 0, 0], "normal": [1, 0, 0]}, new_ids=["solid_m"]),
        ] + rail + [solid("trim", "solid_rail", a)])
        status = s.status()
        refused = [st for st in status if st["status"] != "ok"]
        after = volumes(snap(s))
        ctx.check("Trim cuts a board that a mirror copies, with a fitted cutter", not refused, refused)
        ctx.check("the cut source and its mirror both show the mortise",
                  0 < after.get(a, 0) < 1_000_000 and after.get("solid_m") == after.get(a), after)


def _time_ten_boards(ctx):
    boards = [f"solid_ten_{i}" for i in range(10)]
    setup = [op for i, bid in enumerate(boards) for op in cube(bid, 3000 + i * 50)]
    with closing(Session("")) as s:
        s.sync(setup + [solid("union", *boards)])
        status = s.status()[-1]
        ctx.check("Union of ten overlapping cubes leaves one solid of 5,500,000 mm³",
                  volumes(snap(s)) == {boards[0]: 5_500_000}, status)
        print(f"SOLID TOOLS: ten-board Union {status['ms']:.1f} ms (worker apply)", flush=True)

"""A51: pull components transform whole, with a live component on each side of a mirror."""
from scenario.context import ok, on_rect, snap

requires = ()

BOARD, PIECE = "follow_board", "follow_piece"
COPY, CLEAT = "follow_copy", "follow_cleat"
PAIR = [BOARD, PIECE]
BOTH = PAIR + [COPY, CLEAT]
COMPONENT, OUTER = "follow_component", "follow_mirror"
BOARD_BOX = (2000, 1000, 0, 2100, 1080, 18)
PIECE_BOX = (2020, 1020, 18, 2050, 1045, 43)
BOARD_VOL, PIECE_VOL = 100 * 80 * 18, 30 * 25 * 25

PULL = [
    {"id": "follow_drawing", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [2000, 1000, 0]}, "size": [100, 80]},
    {"id": "follow_stock", "type": "new_board", "target": {"rect": "follow_drawing"}, "distance": 18, "body": BOARD},
    on_rect("follow_profile", BOARD, [0, 0, 1], [2020, 1020, 18], [30, 25]),
    {"id": "follow_pull", "type": "new_board", "target": {"rect": "follow_profile"}, "distance": 25,
     "body": PIECE, "group": COMPONENT},
]
MIRROR = {"id": "follow_m", "type": "mirror", "targets": PAIR, "new_ids": [COPY, CLEAT], "group": OUTER,
          "plane": {"point": [2200, 0, 0], "normal": [1, 0, 0]}}
FLIP = {"id": "follow_f", "type": "mirror", "targets": PAIR, "replace": True,
        "plane": {"point": [1950, 0, 0], "normal": [1, 0, 0]}}


def move(name, targets, vector):
    return {"id": name, "type": "move", "targets": targets, "selection": True, "vector": vector}


def reflected(box, plane):
    x0, y0, z0, x1, y1, z1 = box
    return (2 * plane - x1, y0, z0, 2 * plane - x0, y1, z1)


def shifted(box, vector):
    return tuple(value + offset for value, offset in zip(box, vector * 2))


def geometry(snapshot, pair, boxes):
    boards = [snapshot["boards"][bid] for bid in pair]
    return [
        ("board and piece sit at the expected world bounds", [b["box"] for b in boards] == list(boxes), boards),
        ("the two solids have the volume of the fused board", [b["vol"] for b in boards] == [BOARD_VOL, PIECE_VOL], boards),
    ]


def run(ctx):
    base = ctx.FIX + PULL
    live = base + [MIRROR]
    model = lambda: ctx.S.model
    original = BOARD_BOX, PIECE_BOX
    mirrored = tuple(reflected(box, 2200) for box in original)
    flipped = tuple(reflected(box, 1950) for box in original)

    def action(title, before, op, checks):
        def expect(status, _fixture, result):
            assertions = [ok(status, 1), *checks(result)]
            with ctx.not_checking():
                how, _ = ctx.S.sync(before)
                undone = snap(ctx.S)
                ctx.S.sync(before + [op])
                redo = snap(ctx.S)
            return assertions + [
                ("one undo restores the model before this action", how == "undid 1, applied 0" and undone == expected,
                 (how, undone["groups"])),
                ("the action can be reapplied", redo == result, redo["groups"]),
            ]

        with ctx.not_checking():
            ctx.S.sync(before)
            expected = snap(ctx.S)
        ctx.step(title, before + [op], expect, affects=BOTH)

    def mirror_checks(result):
        m = model()
        outer = m.assemblies()[OUTER]
        source = m.assemblies()[COMPONENT]
        copy = m.assembly_of(m.body(COPY))
        return [
            *geometry(result, PAIR, original), *geometry(result, [COPY, CLEAT], mirrored),
            ("the mirror group holds two separate components",
             outer.SSKind == "mirror" and list(outer.Group) == [source, copy]
             and m.assembly_of(m.body(CLEAT)) == copy and m.is_pulled_component(copy), result["groups"]),
            ("both mirrors keep live native source links",
             m.mirror_source(m.body(COPY)) == m.body(BOARD) and m.mirror_source(m.body(CLEAT)) == m.body(PIECE), ""),
        ]

    action("pulled piece: mirror the component", base, MIRROR, mirror_checks)
    action("pulled piece: flip the component", base, FLIP, lambda b: geometry(b, PAIR, flipped))
    action("pulled piece: move the component", base, move("follow_move", PAIR, [25, 50, 75]),
           lambda b: geometry(b, PAIR, [shifted(box, [25, 50, 75]) for box in original]))
    action("pulled piece: move the outer mirror group", live, move("follow_outer", BOTH, [25, 50, 75]),
           lambda b: geometry(b, PAIR, [shifted(box, [25, 50, 75]) for box in original])
           + geometry(b, [COPY, CLEAT], [shifted(box, [25, 50, 75]) for box in mirrored]))
    action("pulled piece: move a mirrored component inside the group", live, move("follow_copy_move", [COPY, CLEAT], [40, 50, 0]),
           lambda b: geometry(b, PAIR, [shifted(box, [-40, 50, 0]) for box in original])
           + geometry(b, [COPY, CLEAT], [shifted(box, [40, 50, 0]) for box in mirrored]))
    action("pulled piece: move an already mirrored and flipped component", live + [FLIP],
           move("follow_flip_move", PAIR, [50, 0, 0]),
           lambda b: geometry(b, PAIR, [shifted(box, [50, 0, 0]) for box in flipped])
           + geometry(b, [COPY, CLEAT], [shifted(box, [50, 0, 0]) for box in mirrored]))
    action("pulled piece: deleting the source keeps its mirrored geometry", live,
           {"id": "follow_del", "type": "delete", "targets": PAIR},
           lambda b: [("only the mirrored component remains visible", not set(PAIR) & b["boards"].keys(), b["groups"]),
                      *geometry(b, [COPY, CLEAT], mirrored)])
    action("pulled piece: ungroup inside the mirror group", live, {"id": "follow_u", "type": "ungroup", "targets": [PIECE]},
           lambda b: [("the original solids leave their component and stay in the mirror group",
                       COMPONENT not in b["groups"] and all(model().assembly_of(model().body(bid)).AssemblyId == OUTER
                                                           for bid in PAIR), b["groups"]),
                      *geometry(b, PAIR, original), *geometry(b, [COPY, CLEAT], mirrored)])

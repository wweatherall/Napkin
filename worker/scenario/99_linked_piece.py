"""A50: a face pull makes a live, editable piece on loose links and both kinds of row."""
from common import V
from scenario.context import ok, on_rect, snap

requires = ()

SOURCE = "lp_board"
COPIES = ["lp_loose", "lp_1", "lp_2", "lp_3"]
BOARDS = [SOURCE, *COPIES]
PIECE = "lp_piece"
GROUP = "lp_group"
VOLUMES = (300 * 200 * 18, 50 * 50 * 20)
BASE = [
    {"id": "lp_rect", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [3000, 1000, 0]},
     "size": [300, 200]},
    {"id": "lp_stock", "type": "new_board", "target": {"rect": "lp_rect"}, "distance": 18, "body": SOURCE},
    {"id": "lp_copy", "type": "move", "targets": [SOURCE], "vector": [0, 300, 0],
     "copy": True, "new_ids": COPIES[:1]},
]
ROW = {"id": "lp_row", "type": "move", "targets": [SOURCE], "vector": [350, 0, 0],
       "copy": True, "count": 3, "new_ids": COPIES[1:]}
DRAW = {**on_rect("lp_profile", SOURCE, [0, 0, 1], [3150, 1100, 18], [50, 50]), "x": [-1, 0, 0]}
PULL = {"id": "lp_pull", "type": "new_board", "target": {"rect": DRAW["id"]},
        "distance": 20, "body": PIECE, "group": GROUP, "share_piece": True}


def _offset(piece, board):
    return tuple(a - b for a, b in zip(piece["box"][:3], board["box"][:3]))


def _cut(name, body, point, depth):
    rid = name + "_rect"
    return [on_rect(rid, body, [0, 0, 1], point, [10, 10]),
            {"id": name, "type": "push_pull", "target": {"rect": rid}, "distance": -depth}]


def run(ctx):
    model = ctx.S.model
    pieces = {SOURCE: PIECE, **{b: model.linked_pull_id("piece", PIECE, b) for b in COPIES}}
    groups = {SOURCE: GROUP, **{b: model.linked_pull_id("assembly", PIECE, b) for b in COPIES}}
    family = set(BOARDS) | set(pieces.values())

    def paired(b, board_vol=VOLUMES[0], piece_vol=VOLUMES[1], *, uncut=None):
        indexed = b["boards"]
        actual = {bid: (indexed[bid]["vol"], indexed[pid]["vol"], _offset(indexed[pid], indexed[bid]))
                  for bid, pid in pieces.items() if bid in indexed and pid in indexed}
        volumes = dict.fromkeys(BOARDS, (board_vol, piece_vol))
        if uncut is not None:
            volumes[uncut] = VOLUMES
        expected = {bid: (*sizes, (100, 50, 18)) for bid, sizes in volumes.items()}
        return [
            ("every board has a 50 × 50 × 20 piece at its own A48 corner", actual == expected, actual),
            ("each pair has one assembly", all(b["groups"].get(groups[bid]) == sorted((bid, pid))
                                               for bid, pid in pieces.items()), b["groups"]),
            ("the world volumes add up", sum(indexed[bid]["vol"] for bid in family if bid in indexed)
             == sum(sum(sizes) for sizes in volumes.values()), actual),
        ]

    def pull_and_undo(st, a, b):
        checks = [ok(st, len(with_piece)), *paired(b)]
        linked = {model.definition(model.body(pid)).Name for pid in pieces.values() if pid in model.bodies()}
        checks.append(("all pieces share one definition", len(linked) == 1, linked))
        relative = {bid: model.body(bid).Placement.inverse().multiply(model.body(pid).Placement)
                    for bid, pid in pieces.items() if pid in model.bodies()}
        checks.append(("A48 sets the piece origin and x-axis in each board's frame",
                       len(relative) == len(BOARDS) and all(
                           (pose.Base - V(100, 50, 18)).Length < 1e-6
                           and (pose.Rotation.multVec(V(1, 0, 0)) - V(1, 0, 0)).Length < 1e-6
                           for pose in relative.values()), relative))
        with ctx.affects(*family):
            ctx.S.sync(ctx.FIX + before)
        after = ctx.S.model.bodies()
        checks.append(("one undo leaves the five boards and no pulled pieces or assemblies",
                       set(after) - a["boards"].keys() == set(BOARDS)
                       and set(groups.values()).isdisjoint(ctx.S.model.assemblies()), set(after)))
        return checks

    for divide in (False, True):
        before = BASE + [{**ROW, "divide": divide, "vector": [1050 if divide else 350, 0, 0]}, DRAW]
        with_piece = before + [PULL]
        ctx.step(f"linked face pull ({'/3' if divide else '3x'}) and one undo", ctx.FIX + with_piece, pull_and_undo,
                 affects=family)

    # Keep exercising the array relationships on the distributed row built above.
    first, second = COPIES[1:3]
    new_piece = "lp_again"
    inside = on_rect("lp_inscribed", SOURCE, [0, 0, 1], [3200, 1100, 18], [50, 50])
    inside_pull = {"id": "lp_inside", "type": "new_board", "target": {"rect": inside["id"]},
                   "distance": 20, "body": new_piece, "assembly": GROUP}
    more = {SOURCE: new_piece, **{bid: model.linked_pull_id("piece", new_piece, bid) for bid in COPIES}}

    def inside_counts(st, a, b, expected):
        added = set(b["boards"]) - family - a["boards"].keys()
        paired_pieces = {bid for bid, pid in more.items() if pid in b["groups"][groups[bid]]}
        return [ok(st, 2), ("pieces join the expected existing assemblies",
                            added == {more[bid] for bid in expected} and paired_pieces == expected, added)]

    ctx.step("linked face pull: B inside the assembly adds a single board", ctx.FIX + with_piece + [inside, inside_pull],
             lambda st, a, b: inside_counts(st, a, b, {SOURCE}), affects=family | {new_piece})
    ctx.step("linked face pull: a default pull inside the assembly adds a piece to each copy",
             ctx.FIX + with_piece + [inside, {**inside_pull, "share_piece": True}],
             lambda st, a, b: inside_counts(st, a, b, set(BOARDS)), affects=family | set(more.values()))
    cut_board = _cut("lp_board_hole", SOURCE, [3020, 1020, 18], 18)
    cut_piece = _cut("lp_piece_hole", PIECE, [3110, 1060, 38], 20)
    cut_ops = with_piece + cut_board + cut_piece
    ctx.step("linked face pull: later cuts reach every board and every piece", ctx.FIX + cut_ops,
             lambda st, a, b: [ok(st, len(cut_ops)), *paired(b, VOLUMES[0] - 1800, VOLUMES[1] - 2000)],
             affects=family)

    def unique_piece(st, a, b):
        parent = model.body(first)
        piece = model.body(pieces[first])
        return [ok(st, 1), *paired(b),
                ("the piece and its board were made unique, the others still linked (I135)",
                 not model.is_instance(piece) and not model.is_instance(parent)
                 and model.is_instance(model.body(PIECE)), (piece.TypeId, parent.TypeId))]

    piece_unique = {"id": "lp_piece_unique", "type": "make_unique", "targets": [pieces[first]]}
    ctx.step("linked face pull: Make Unique on a piece takes its board", ctx.FIX + with_piece + [piece_unique],
             unique_piece, affects=family)

    unique = {"id": "lp_unique", "type": "make_unique", "targets": [first]}
    detach = {"id": "lp_detach", "type": "detach", "targets": [second]}

    def unique_and_detached(st, a, b):
        u, d = model.body(first), model.body(second)
        up, dp = model.body(pieces[first]), model.body(pieces[second])
        return [ok(st, 6), *paired(b, VOLUMES[0] - 1800, VOLUMES[1] - 2000, uncut=first),
                ("making the board unique kept its independently editable piece in the row",
                 not model.is_instance(u) and not model.is_instance(up) and model.row_slot(u) is not None,
                 (u.TypeId, up.TypeId)),
                ("detaching kept the piece and both links", model.row_slot(d) is None
                 and model.definition(d) == model.definition(model.body(SOURCE))
                 and model.definition(dp) == model.definition(model.body(PIECE)), (d.TypeId, dp.TypeId))]

    ctx.step("linked face pull: later cuts reach the detached pair and leave the unique pair whole",
             ctx.FIX + with_piece + [unique, detach] + cut_board + cut_piece, unique_and_detached, affects=family)

    def move_row(st, a, b):
        indexed = b["boards"]
        y = {bid: indexed[bid]["box"][1] for bid in BOARDS}
        expected_y = dict.fromkeys(BOARDS, 1100)
        expected_y.update({COPIES[0]: 1300, second: 1000})
        return [ok(st, 2), *paired(b), ("row moves once and the detached pair stays put", y == expected_y, y)]

    move = {"id": "lp_move", "type": "move", "targets": sorted(family - {COPIES[0], second, pieces[COPIES[0]],
                                                                            pieces[second]}),
            "selection": True, "vector": [0, 100, 0]}
    ctx.step("linked face pull: move a row of pairs with a detached pair nearby", ctx.FIX + with_piece + [detach, move],
             move_row, affects=family)

    nudge = {"id": "lp_nudge", "type": "move", "targets": [first, pieces[first]], "selection": True,
             "detach": True, "vector": [25, 0, 0]}
    ctx.step("linked face pull: nudge one pair inside the row",
             ctx.FIX + with_piece + [nudge], lambda st, a, b: [
        ok(st, 1), *paired(b),
        ("the nudged board and its piece move once", b["boards"][first]["box"][0] == 3375
         and b["boards"][pieces[first]]["box"][0] == 3475 and model.row_slot(model.body(first)) is not None,
         (b["boards"][first], b["boards"][pieces[first]]))], affects=family)

    loose = COPIES[0]
    mirror = {"id": "lp_mirror", "type": "mirror", "targets": [loose, pieces[loose]],
              "plane": {"normal": [1, 0, 0], "point": [3500, 0, 0]}, "new_ids": ["lp_m_board", "lp_m_piece"]}
    delete = {"id": "lp_delete", "type": "delete", "targets": [loose, pieces[loose]]}

    def mirror_delete(st, a, b):
        indexed = b["boards"]
        mirror_board, mirror_piece = indexed.get("lp_m_board", {}), indexed.get("lp_m_piece", {})
        checks = [ok(st, 2),
                  ("both shapes mirror together", mirror_board.get("box") == (3700, 1300, 0, 4000, 1500, 18)
                   and mirror_piece.get("box") == (3850, 1350, 18, 3900, 1400, 38), (mirror_board, mirror_piece)),
                  ("deleting a pair removes both of its visible boards", loose not in indexed
                   and pieces[loose] not in indexed, list(indexed))]
        ctx.S.sync(ctx.FIX + with_piece + [mirror])
        return checks + [("undo restores both of the deleted shapes",
                          all(bid in model.bodies() for bid in delete["targets"]), model.bodies().keys())]

    ctx.step("linked face pull: mirror, delete and restore a pair", ctx.FIX + with_piece + [mirror, delete],
             mirror_delete, affects=family)

    delete_source = {"id": "lp_delete_source", "type": "delete", "targets": [SOURCE, PIECE]}

    def new_row_source(st, a, b):
        boards = b["boards"]
        heir = model.body(first)
        holder = model.arrays_of(heir)[0]
        checks = [ok(st, 1),
                  ("the next assembly anchors the row", holder.SSSource == first
                   and model.assembly_of(heir).SSParentArray == holder.Name, holder.SSSource),
                  ("the remaining boards and pieces keep their places", SOURCE not in boards and PIECE not in boards
                   and all(_offset(boards[pieces[bid]], boards[bid]) == (100, 50, 18) for bid in COPIES)
                   and boards[first]["box"][0] == 3350, boards[first])]
        ctx.S.sync(ctx.FIX + with_piece)
        return checks + paired(snap(ctx.S))

    ctx.step("linked face pull: delete the original pair and promote the next assembly",
             ctx.FIX + with_piece + [delete_source], new_row_source, affects=family)

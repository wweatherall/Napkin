"""The H687 five-panel door as ops, drawn the way a person would with H699's ties on (inches -> mm): two stiles,
six rails each drawn from the left stile's face to the right stile's face (the bottom and top from the corner),
a 1/2" x 3/4" tenon pulled off each end of every rail, five panels drawn in the openings 1/2" up, and each stile
trimmed by the rails (the mortises)."""
IN = 25.4
TIES = dict(between_faces=True, corner=True, drawn_on_face=True, trim_follows_cutter=True, copies_tie=True,
            move_unties=True, property_edit_unties=True, move_snap_ties=False)


def board(ops, bid, x, y, w, h, t=1.75, z=0.0):
    ops.append({"id": f"r_{bid}", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [x * IN, y * IN, z * IN]},
                "size": [w * IN, h * IN]})
    ops.append({"id": f"n_{bid}", "type": "new_board", "target": {"rect": f"r_{bid}"}, "distance": t * IN,
                "body": bid, "ties": dict(TIES)})


def tenon(ops, bid, x, y, h, side):
    """A 3/4"-thick tenon, h - 1" tall, 1" long, pulled (joined) off the rail's end face at x."""
    face = {"body": bid, "normal": [side, 0, 0], "point": [x * IN, (y + 0.5) * IN, 0.5 * IN]}
    ops.append({"id": f"r_t{bid}{side}", "type": "rect", "plane": {"on": face}, "size": [(h - 1) * IN, 0.75 * IN]})
    ops.append({"id": f"p_t{bid}{side}", "type": "push_pull", "target": {"rect": f"r_t{bid}{side}"}, "distance": 1 * IN})


def door_ops(with_joinery=True):
    ops = []
    board(ops, "stile_l", 0, 0, 5, 80)
    board(ops, "stile_r", 27, 0, 5, 80)
    rails = [("rail_bottom", 0, 9), ("rail_1", 19, 4), ("rail_2", 33, 4), ("rail_3", 47, 4), ("rail_4", 61, 4),
             ("rail_top", 75, 5)]
    for bid, y, h in rails:
        board(ops, bid, 5, y, 22, h)
    openings = [(9, 19), (23, 33), (37, 47), (51, 61), (65, 75)]
    for i, (y0, y1) in enumerate(openings):
        board(ops, f"panel_{i + 1}", 5, y0, 22, y1 - y0, t=0.75, z=0.5)
    if with_joinery:
        for bid, y, h in rails:
            tenon(ops, bid, 5, y, h, -1)
            tenon(ops, bid, 27, y, h, 1)
        for stile in ("stile_l", "stile_r"):
            for bid, _, _ in rails:
                ops.append({"id": f"t_{stile}_{bid}", "type": "solid", "kind": "trim", "targets": [bid, stile], "follow": True})
    return ops

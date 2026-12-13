"""Reduced replay of 142205: one 1 mm curved-edge chamfer works, its opposite fails."""
from scenario.context import face, ok, only

requires = ()

BLANK = "h522_blank"
CUTTER = "h522_cutter"
TOP = {"origin": [0, 0, 0], "normal": [0, 0, 1]}
LEFT = [-1, 0, 0]


def edge(body, a, b):
    return {"body": body, "a": list(a), "b": list(b)}


def board(body, width, length, thickness):
    rect = body + "_rect"
    return [
        {"id": rect, "type": "rect", "plane": TOP, "size": [width, length]},
        {"id": body + "_pad", "type": "new_board", "target": {"rect": rect}, "distance": thickness, "body": body},
    ]


def trim(name, start, end, point, distance, lines, outline):
    return [
        {"id": name, "type": "line", "plane": {"on": face(BLANK, LEFT, start)}, "end": end,
         "snap_end": True, "snap_start": True},
        {"id": name + "_cut", "type": "push_pull", "distance": distance, "reach": [BLANK], "through": True,
         "target": {"face": face(BLANK, LEFT, point),
                    "region": {"holes": [], "lines": lines, "normal": LEFT, "outline": outline}}},
    ]


def run(ctx):
    # Round the cutting block and subtract it from a blank with a taper cut into one end.
    t = 27.325
    corners = [(0, 0), (85.5, 0), (85.5, 130.5), (0, 130.5)]
    cutter_edges = [edge(CUTTER, (*p, 0), (*p, t)) for p in corners]
    for z in (0, t):
        cutter_edges.extend(edge(CUTTER, (*a, z), (*b, z)) for a, b in zip(corners, corners[1:] + corners[:1]))

    length_at_side = 149.999984741211
    step_at_side = 119.999992370605
    taper = "h522_taper"
    end = "h522_end"
    ops = (board(CUTTER, 85.5, 130.5, t)
           + [{"id": "h522_round_cutter", "type": "fillet", "radius": 13, "targets": cutter_edges}]
           + board(BLANK, 96.8, 150, 22)
           + trim(taper, [0, length_at_side, -4.76837129781416e-08], [0, 90, 22],
                  [0, 138.998, 12.351], -96.7999877929688, [taper],
                  [[0, length_at_side, 0], [0, 90, 22], [0, length_at_side, 22]])
           + trim(end, [0, step_at_side, 11], [0, 120, 0],
                  [0, 134.097, 1.29], -96.8000335693359, [taper, end],
                  [[0, length_at_side, 0], [0, 120, 0], [0, step_at_side, 11]]))
    ops.extend([
        {"id": "h522_thicken", "type": "push_pull", "distance": 6,
         "target": {"face": face(BLANK, [0, 0, -1], [77.077, 81.765, 0])}},
        {"id": "h522_place_cutter", "type": "move", "targets": [CUTTER], "vector": [5, 10, 0]},
        {"id": "h522_subtract", "type": "solid", "kind": "subtract", "inside": True, "targets": [CUTTER, BLANK]},
    ])

    # Keep both rounds on the blank. Removing either makes the opposite chamfer work.
    side_edges = [((0, 0, 22), (96.8, 0, 22))]
    for x in (96.8, 0):
        side = [(x, 0, 22), (x, 90, 22), (x, 120, 11), (x, 120, 0)]
        side_edges.extend(zip(side, side[1:]))
        side_edges.extend([((x, 0, 22), (x, 0, -6)), ((x, 120, -6), (x, 120, 0))])
    ops.extend([
        {"id": "h522_round_sides", "type": "fillet", "radius": 3, "targets": [edge(BLANK, a, b) for a, b in side_edges]},
        {"id": "h522_round_end", "type": "fillet", "radius": 2,
         "targets": [edge(BLANK, (18, 120, 0), (77.5, 120, 0))]},
        {"id": "h522_first", "type": "chamfer", "size": 1,
         "targets": [edge(BLANK, (89.09, 94.871, 20.214), (90.138, 102.624, 17.371))]},
    ])
    opposite = {"id": "h522_opposite", "type": "chamfer", "size": 1, "targets": [
        edge(BLANK, (5.776360043827797, 98.8630174160516, 18.75022612098754),
             (5.521445221108079, 100.99103887044134, 17.969951389277174))]}

    first_volume = None

    def first(st, before, after):
        nonlocal first_volume
        first_volume = after["boards"].get(BLANK, {}).get("vol")
        return [ok(st, len(ops)), only(before, after, {BLANK})]

    def refused(st, before, after):
        last = st[-1]
        message = last.get("message", "")
        model = ctx.S.model
        body = model.definition(model.body(BLANK))
        return [
            ok(st[:-1], len(ops)),
            ("opposite edge refused", last["status"] == "failed", last),
            ("a plain reason", "curved edge" in message and "no size that fits" in message and "0.001 mm" in message,
             message),
            ("first chamfer kept", body.Tip.TypeId == "PartDesign::Chamfer" and body.Tip.SSOp == "h522_first"
             and first_volume is not None and abs(after["boards"][BLANK]["vol"] - first_volume) < 0.01, body.Tip.Label),
            only(before, after, {BLANK}),
        ]

    ctx.step("chamfer on the first side of William's tapered blank", ctx.FIX + ops, first)
    ctx.step("refuse the 1 mm chamfer on the opposite side", ctx.FIX + ops + [opposite], refused)

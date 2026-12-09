"""H401 (T320): pulling a box's bottom face after a float32-noisy region cut leaves no seam edge at the old bottom."""
from scenario.context import face, ok, only

requires = ()


def run(ctx):
    # Box at [800..896.8, 0..150, 0..22], matching 210807's b5 with float32 ULP noise on the cut line.
    ops = [
        {"id": "h401_r", "type": "rect", "corner": [800.0, 0.0], "size": [96.8, 150.0],
         "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0.0, 0.0, 1.0]}},
        {"id": "h401_nb", "type": "new_board", "body": "h401_b", "distance": 22.0,
         "target": {"rect": "h401_r"}},
        {"id": "h401_l1", "type": "line",
         "plane": {"on": face("h401_b", [-1.0, 0.0, 0.0], [800.0, 149.999984741211, 0.0])},
         "end": [800.0, 90.0, 22.0]},
        {"id": "h401_pp1", "type": "push_pull", "distance": -96.8, "through": True,
         "target": {
             "face": face("h401_b", [-1.0, 0.0, 0.0], [800.0, 138.0, 12.0]),
             "region": {"holes": [], "lines": ["h401_l1"], "normal": [-1.0, 0.0, 0.0],
                        "outline": [[800.0, 149.999984741211, 0.0], [800.0, 90.0, 22.0],
                                    [800.0, 149.999984741211, 22.0]]}}},
        {"id": "h401_l2", "type": "line",
         "plane": {"on": face("h401_b", [-1.0, 0.0, 0.0], [800.0, 119.999992370605, 11.0])},
         "end": [800.0, 120.0, 0.0]},
        {"id": "h401_pp2", "type": "push_pull", "distance": -96.8, "through": True,
         "target": {
             "face": face("h401_b", [-1.0, 0.0, 0.0], [800.0, 134.0, 1.3]),
             "region": {"holes": [], "lines": ["h401_l1", "h401_l2"], "normal": [-1.0, 0.0, 0.0],
                        "outline": [[800.0, 149.999984741211, 0.0], [800.0, 120.0, 0.0],
                                    [800.0, 119.999992370605, 11.0]]}}},
        {"id": "h401_pull", "type": "push_pull", "distance": 6.0,
         "target": {"face": face("h401_b", [0.0, 0.0, -1.0], [850.0, 60.0, 0.0])}},
    ]

    def check_no_seam(st, a, b):
        sh = ctx.S.model.world_shape(ctx.S.model.body("h401_b"))
        y120_faces = [f for f in sh.Faces if f.normalAt(0, 0).y > 0.99]
        z0_edges = [e for e in sh.Edges
                    if abs(e.Vertexes[0].Point.z) < 1e-3 and abs(e.Vertexes[-1].Point.z) < 1e-3]
        return [
            ok(st, 7), only(a, b, {"h401_b"}),
            ("box has 7 faces (no split at old bottom)", len(sh.Faces) == 7, len(sh.Faces)),
            ("front y=120 face is one face", len(y120_faces) == 1, len(y120_faces)),
            ("no horizontal seam edge at z=0", len(z0_edges) == 0, len(z0_edges)),
        ]

    ctx.step("pulling bottom face after float32-noisy cut leaves no seam", ctx.FIX + ops, check_no_seam)

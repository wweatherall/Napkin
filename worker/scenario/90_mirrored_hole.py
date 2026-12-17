"""14. a hole into the side that the mirror carries across (T76); 14b. a screw hole into a mirrored dowel's round
side goes into its source, inward on both, square to the surface (T336)."""
import math

from scenario.context import face, ok, on_rect, only

requires = ()

MX, MR, MH = 26000.0, 30.0, 80.0      # a dowel at (MX, 0, 0), mirrored across x = MX + 100


def run(ctx):
    FIX = ctx.FIX
    step = ctx.step

    # 14. a hole into the side that the mirror carries across
    HOLE_L = [on_rect("s14r", "left", [-1, 0, 0], [0, 200, 100], [30, 30]),
              {"id": "s14", "type": "push_pull", "target": {"rect": "s14r"}, "distance": -18, "through": True}]
    step("cut a through-hole in the left side", FIX + HOLE_L, lambda st, a, b: [
        ok(st, 2), only(a, b, {"left", "right"}),
        ("left lost 30 x 30 x 18", abs(a["boards"]["left"]["vol"] - b["boards"]["left"]["vol"] - 30 * 30 * 18) < 0.1,
         b["boards"]["left"]["vol"]),
        ("the mirror has it too", b["boards"]["right"]["vol"] == b["boards"]["left"]["vol"], b["boards"]["right"]["vol"])],
         affects={"right"})
    ctx.actions.update(HOLE_L=HOLE_L)

    # 14b. a screw hole into the mirrored dowel's round side, facing its source: the hole goes into the source (as
    # Push/Pull's cuts do), and the mirror shows it where it was picked, drilled inward, not reversed.
    import FreeCAD as App
    dowel = [{"id": "s14d_c", "type": "circle", "plane": {"origin": [MX, 0, 0], "normal": [0, 0, 1]}, "radius": MR},
             {"id": "s14d_p", "type": "new_board", "target": {"rect": "s14d_c"}, "distance": MH, "body": "s14_dowel"},
             {"id": "s14d_m", "type": "mirror", "targets": ["s14_dowel"], "new_ids": ["s14_dowel_m"], "group": "s14_dg",
              "plane": {"point": [MX + 100, 0, 0], "normal": [1, 0, 0]}}]
    a = math.radians(160)
    n = (math.cos(a), math.sin(a), 0.0)
    p = (MX + 200 + MR * n[0], MR * n[1], 30.0)
    hole = {"id": "s14h", "type": "hole", "face": face("s14_dowel_m", n, p), "center": list(p), "diameter": 4.4,
            "depth_type": "through", "cut_type": "countersink", "cut_diameter": 8.1, "cut_angle": 82, "preset": "#8"}
    full = math.pi * MR * MR * MH

    def mirrored(st, a_, b):
        m = ctx.S.model
        mine = m.world_shape(m.body("s14_dowel_m"))
        src = m.world_shape(m.body("s14_dowel"))
        P, N = App.Vector(*p), App.Vector(*n)
        R = App.Vector(2 * (MX + 100) - p[0], p[1], p[2])            # the picked point, reflected onto the source
        walls = [f.Surface for f in mine.Faces if type(f.Surface).__name__ == "Cylinder" and abs(f.Surface.Radius - 2.2) < 1e-6]
        return [ok(st, 4), only(a_, b, {"s14_dowel", "s14_dowel_m"}),
                ("drilled inward where picked: no wood 5 mm in along the hole",
                 not mine.isInside(P - N * 5, 1e-6, True) and mine.isInside(P - N * 5 + App.Vector(0, 0, 10), 1e-6, True), p),
                ("its wall square to the surface at the pick", len(walls) == 1 and abs(abs(walls[0].Axis.dot(N)) - 1) < 1e-6,
                 [(w.Center, w.Axis) for w in walls]),
                ("the source has it, reflected", not src.isInside(R - App.Vector(-N.x, N.y, 0) * 5, 1e-6, True), R),
                ("both lose the same, a hole's worth", abs(mine.Volume - src.Volume) < 1e-3 and 900 < full - mine.Volume < 1000,
                 (full - mine.Volume, full - src.Volume))]
    step("a screw hole into a mirrored dowel's round side", FIX + dowel + [hole], mirrored,
         affects={"s14_dowel", "s14_dowel_m"})

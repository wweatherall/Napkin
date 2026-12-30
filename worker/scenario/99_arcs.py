"""I60/P21: compare the viewport's arc regions with exact FreeCAD joins and cuts."""
import json
import math
from pathlib import Path

import Part
from common import V
from scenario.context import face, ok
from test_link import run_with_timeout
from find_programs import godot

requires = ()


def run(ctx):
    viewport = Path(__file__).resolve().parents[2] / "viewport"
    output = Path(ctx.TESTDIR).resolve() / "arc-prediction.json"
    result = run_with_timeout(
        [godot(), "--headless", "--path", str(viewport),
         "--script", "res://test_regions.gd", "--", "--arc-output=" + str(output)],
        capture_output=True, text=True, timeout=30,
    )
    ctx.check("arc: viewport region predictions passed", result.returncode == 0, result.stdout + result.stderr)
    if result.returncode:
        return
    prediction = json.loads(output.read_text())
    board = "arc_stock"
    radius = 72.5
    sweep = 4 * math.atan2(20, 50)
    area = 5000 + radius**2 * (sweep - math.sin(sweep)) / 2
    base = [
        dict(id="arc_base", type="rect", plane={"origin": [800, 0, 0], "normal": [0, 0, 1]}, size=[100, 100]),
        dict(id="arc_board", type="new_board", target={"rect": "arc_base"}, distance=20, body=board),
    ]
    arc = dict(id="divider_arc", type="arc", plane={"on": face(board, (0, 0, 1), (850, 0, 20))},
               mid=[870, 50, 20], end=[850, 100, 20], snap_start=True, snap_end=True)
    region = {k: prediction[k] for k in ("outline", "holes", "normal")}
    region["lines"] = [arc["id"]]
    target = dict(face=face(board, (0, 0, 1), (830, 50, 20)), region=region)
    for distance in (10, -10):
        push = dict(id="arc_push", type="push_pull", target=target, distance=distance)

        def exact(st, _before, _after, depth=distance):
            model = ctx.S.model
            shape = model.world_shape(model.body(board))
            native_area = (shape.Volume - 200000) / depth
            sketch = next((o for o in ctx.S.doc.Objects if getattr(o, "SSLineId", "") == arc["id"]), None)
            arc_check = (("saved as one fully constrained sketch arc",
                          sketch is not None and sketch.FullyConstrained
                          and abs(sketch.Geometry[0].Radius - radius) < 1e-8,
                          sketch.Geometry if sketch is not None else None)
                         if depth > 0 else
                         ("cut retires covered face arc", sketch is None, sketch))
            return [ok(st, 4), arc_check,
                    ("solid has exact arc-bounded volume", abs(native_area - area) < 0.002, native_area),
                    ("prediction agrees within native_region bound",
                     abs(native_area - prediction["area"]) <= max(0.001, 400 * 0.2, 10000 * 0.005), prediction["area"]),
                    ("solid has a cylindrical face at the native radius",
                     any(type(f.Surface).__name__ == "Cylinder" and abs(f.Surface.Radius - radius) < 1e-8
                         for f in shape.Faces), ""),
                    ("other side retains original top", any(f.normalAt(0, 0).z > 0.999
                     and f.isInside(V(885, 50, 20), 0.001, True) for f in shape.Faces), "")]

        ctx.step("arc region push %s" % distance, ctx.FIX + base + [arc, push], exact)

    # A loose profile uses the same native refinement path as a board face.
    profile = dict(base[0], plane={"origin": [800, 0, 20], "normal": [0, 0, 1]})
    loose_arc = dict(arc, plane={"origin": [850, 0, 20], "normal": [0, 0, 1]})
    extrude = dict(id="arc_profile_push", type="new_board", target={"rect": profile["id"], "region": region},
                   distance=10, body="arc_profile_stock")
    def exact_profile(st, _before, _after):
        model = ctx.S.model
        volume = model.world_shape(model.body(extrude["body"])).Volume
        return [ok(st, 3), ("only the exact cell is extruded", abs(volume - area * 10) < 0.002, volume)]

    ctx.step("arc splits a loose rectangle profile", ctx.FIX + [profile, loose_arc, extrude], exact_profile)

    # The words too: without Napkin's own refusal FreeCAD fails as well, but says nothing useful (G10; planted faults, 2026-12-26).
    for label, mid, words in [("collinear", [850, 50, 20], "must not be collinear"),
                              ("off-plane", [870, 50, 21], "must lie on the drawing plane"),
                              ("coincident", [850, 0, 20], "three distinct points"),
                              ("non-finite", ["inf", 50, 20], "three numbers")]:
        ctx.step("arc rejects " + label, ctx.FIX + base + [dict(arc, mid=mid)], lambda st, a, b, words=words: [
            ("failed without creating a drawing", st[-1]["status"] == "failed"
             and all(getattr(o, "SSLineId", "") != arc["id"] for o in ctx.S.doc.Objects), st[-1]),
            ("says why", words in (st[-1].get("message") or ""), st[-1])])

    # H676: a 2-point arc on a 15-degree tilted face with each point nudged 0.01 mm off the face.
    ang = math.radians(15)
    s15, c15 = math.sin(ang), math.cos(ang)
    n15 = (s15, 0.0, c15)
    def on_tilt(u, v, nudge=0.0):
        return [950 + u * c15 + 20 * s15 + nudge * s15, v, -u * s15 + 20 * c15 + nudge * c15]
    tilt_base = [
        dict(id="tilt_base", type="rect", plane={"origin": [950, 0, 0], "normal": [0, 0, 1]}, size=[100, 100]),
        dict(id="tilt_board", type="new_board", target={"rect": "tilt_base"}, distance=20, body="arc_tilt"),
        dict(id="tilt_rot", type="rotate", targets=["arc_tilt"], centre=[950, 50, 0], axis=[0, 1, 0], angle=15),
    ]
    tilt_arc = dict(
        id="tilt_arc", type="arc",
        plane={"on": face("arc_tilt", n15, on_tilt(50, 10, 0.01))},
        mid=on_tilt(70, 50, -0.01),
        end=on_tilt(50, 90, 0.01),
    )

    def tilted_arc_ok(st, _before, _after):
        sketch = next((o for o in ctx.S.doc.Objects if getattr(o, "SSLineId", "") == "tilt_arc"), None)
        if sketch is None:
            return [ok(st, 4)]
        model = ctx.S.model
        _, target_face, _ = model.resolve_face(face("arc_tilt", n15, on_tilt(50, 50)))
        edge = Part.getShape(sketch).Edges[0]
        p_mid = edge.valueAt((edge.FirstParameter + edge.LastParameter) / 2)
        dists = [target_face.distToShape(Part.Vertex(pt))[0]
                 for pt in (edge.Vertexes[0].Point, p_mid, edge.Vertexes[-1].Point)]
        return [ok(st, 4),
                ("tilted arc is fully constrained with exact 50 mm radius",
                 sketch.FullyConstrained and abs(sketch.Geometry[0].Radius - 50.0) < 1e-6, sketch.Geometry),
                ("all three arc points lie on the exact 15-degree face",
                 max(dists) < 1e-6, dists)]

    ctx.step("2-point arc on 15-degree face with 0.01 mm nudges", ctx.FIX + tilt_base + [tilt_arc], tilted_arc_ok)
    ctx.step("tilted-face arc still rejects 0.05 mm off-plane mid",
             ctx.FIX + tilt_base + [dict(tilt_arc, mid=on_tilt(70, 50, 0.05))],
             lambda st, a, b: [
                 ("failed without creating a drawing", st[-1]["status"] == "failed"
                  and all(getattr(o, "SSLineId", "") != "tilt_arc" for o in ctx.S.doc.Objects), st[-1])])

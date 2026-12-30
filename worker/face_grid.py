"""H627 (T400, docs/proposals/T392-curved-face-grid.md): the frame a screw grid on a curved face is measured in.
A face ruled by a straight direction (a cylinder, an arc extrusion, an extruded spline or ogee) has two real lengths:
s along its profile and t along the extrusion. `face_grid` returns the profile edge at t = 0 as a dense polyline with
cumulative lengths, plus the extrusion's direction and length: the window then snaps by itself, at once (G01), and the
worker re-projects the chosen point on the true surface when the hole is drilled (hole.py drill_frame).
A closed profile (a whole cylinder, H805) is marked `closed`, a circle also `round`: its polyline starts where the
curve is furthest along the model's first axis square to the extrusion (+X, or +Y for a cylinder along X) and runs
right-handed about it, so a grid counted from s = 0 sits on the model's axis directions.
Cones, spheres and anything else are not ruled this way: the reply says so (`frame: null`, `reason`)."""
import math

from common import V, board_label, is_flat

DEFLECTION = 0.01      # mm: how far the polyline may sit inside the true curve
TRANSLATE_TOL = 1e-3   # mm: the far profile is the near one moved by the extrusion, to this
MAX_POINTS = 2000
MIN_RADIUS = 3.0       # mm: a curve tighter than this can't take a flat drawing (H806)
ROUND_DEFLECTION = 0.001   # mm: a whole circle, so steps fitted round it land on the true arc


def _key(p):
    return (round(p.x, 6), round(p.y, 6), round(p.z, 6))


def _start_direction(d):
    """The model's first axis that isn't (nearly) along `d`, squared to it: where a closed profile's s = 0 lies."""
    axis = V(1, 0, 0) if abs(d.x) < 0.9 else V(0, 1, 0)
    ref = axis - d * axis.dot(d)
    return ref * (1.0 / ref.Length)


def _straight(edge):
    """A side of the face that runs straight, whatever curve type a boolean left it as (a through cut's bore keeps a
    BSpline seam)."""
    if edge.Curve.TypeId == "Part::GeomLine":
        return True
    if edge.isClosed():
        return False
    ends = edge.valueAt(edge.FirstParameter), edge.valueAt(edge.LastParameter)
    return abs(edge.Length - (ends[1] - ends[0]).Length) < TRANSLATE_TOL


def closed_profile(edge, d):
    """-> (points, cum, round) of a closed profile `edge` square to `d`: the last point repeats the first."""
    ref = _start_direction(d)
    side = d.cross(ref)
    if edge.Curve.TypeId == "Part::GeomCircle":
        centre, r = edge.Curve.Center, edge.Curve.Radius
        half = math.acos(max(-1.0, 1.0 - ROUND_DEFLECTION / r))
        n = min(4 * max(9, math.ceil(math.pi / half / 4)), MAX_POINTS)      # a multiple of 4: the axis directions are corners
        angles = [2 * math.pi * i / n for i in range(n + 1)]
        pts = [centre + ref * (r * math.cos(a)) + side * (r * math.sin(a)) for a in angles]
        return pts, [r * a for a in angles], True
    pts = edge.discretize(Deflection=DEFLECTION)
    if len(pts) > MAX_POINTS:
        pts = edge.discretize(Number=MAX_POINTS)
    pts = pts[:-1] if (pts[0] - pts[-1]).Length < TRANSLATE_TOL else pts
    if sum(p.cross(q).dot(d) for p, q in zip(pts, pts[1:] + pts[:1])) < 0:
        pts = pts[::-1]
    start = max(range(len(pts)), key=lambda i: pts[i].dot(ref))
    pts = pts[start:] + pts[:start] + [pts[start]]
    cum = [0.0]
    for p, q in zip(pts, pts[1:]):
        cum.append(cum[-1] + (q - p).Length)
    scale = edge.Length / cum[-1]
    return pts, [c * scale for c in cum], False


def ruled_frame(face):
    """-> (frame, None) or (None, why). The frame's s counts from the profile's end that is lower in (x, y, z) order,
    and t from the profile edge that is lower in that order: one fixed rule, so the same board gives the same grid."""
    outer = face.OuterWire.Edges
    curved = [e for e in outer if not _straight(e)]
    if len(curved) != 2:
        return None, "its outline isn't two profile curves joined by straight sides"
    a, b = sorted(curved, key=lambda e: _key(e.CenterOfMass))
    if a.isClosed() != b.isClosed():
        return None, "only one of its two ends is a closed curve"
    shift = b.CenterOfMass - a.CenterOfMass
    length_t = shift.Length
    if length_t < TRANSLATE_TOL or abs(a.Length - b.Length) > TRANSLATE_TOL * max(1.0, a.Length):
        return None, "its two ends aren't the same curve (a cone, sphere or slanted cut)"
    ends_b = [b.valueAt(b.FirstParameter), b.valueAt(b.LastParameter)]
    for end in (a.valueAt(a.FirstParameter), a.valueAt(a.LastParameter)):
        if min((end + shift - q).Length for q in ends_b) > TRANSLATE_TOL:
            return None, "its two ends aren't the same curve moved along a straight line"
    d = shift * (1.0 / length_t)
    if a.isClosed():
        pts, cum, is_round = closed_profile(a, d)
        return _frame(d, a.Length, length_t, pts, cum, True, is_round), None
    pts = a.discretize(Deflection=DEFLECTION)
    if len(pts) > MAX_POINTS:
        pts = a.discretize(Number=MAX_POINTS)
    if _key(pts[0]) > _key(pts[-1]):
        pts = pts[::-1]
    cum = [0.0]
    for p, q in zip(pts, pts[1:]):
        cum.append(cum[-1] + (q - p).Length)
    scale = a.Length / cum[-1]             # the chords fall a hair short of the arc: the true length is the wood's
    cum = [c * scale for c in cum]
    return _frame(d, a.Length, length_t, pts, cum, False, False), None


def _frame(d, length_s, length_t, pts, cum, closed, is_round):
    return {"kind": "ruled", "t_dir": [d.x, d.y, d.z], "length_s": length_s, "length_t": length_t,
            "profile": [[p.x, p.y, p.z] for p in pts], "cum": cum, "closed": closed, "round": is_round}


def why_not(face, u, v, board):
    """The reason `face` can't take a drawing at surface parameters (u, v), or None."""
    srf = face.Surface
    try:
        bends = [abs(srf.curvature(u, v, which)) for which in ("Min", "Max")]
    except RuntimeError:        # FreeCAD has no curvature at a sphere's pole or a cone's tip
        bends = [1.0, 1.0]
    if min(bends) > 1e-6:
        return f"that face of {board} curves two ways; draw on a flat face, or one that curves one way"
    if max(bends) > 1.0 / MIN_RADIUS:
        return f"that face of {board} curves too tightly to draw on. Pick a flat face or a radius of at least {MIN_RADIUS:g} mm"
    _, why = ruled_frame(face)
    if why:
        return f"that face of {board} can't be drawn on: {why}"
    return None


def face_grid(model, ref):
    """The reply fields for a hover on a curved face `ref` ({body, normal, point}): `frame` and, without one, `reason`;
    `draw_refused` says why nothing flat can be drawn there, or is empty."""
    _obj, face, wanted = model.resolve_drill_face(ref, surfaces=None)
    if is_flat(face):
        return {"frame": None, "reason": "a flat face has the flat grid", "draw_refused": ""}
    frame, why = ruled_frame(face)
    from common import vec
    from hole import drill_frame
    point, _ = drill_frame(face, vec(ref["point"]), wanted)
    refused = why_not(face, *face.Surface.parameter(point), board_label(ref["body"]))
    return {"frame": frame, "reason": why or "", "draw_refused": refused or ""}

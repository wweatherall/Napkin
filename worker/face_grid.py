"""H627 (T400, docs/proposals/T392-curved-face-grid.md): the frame a screw grid on a curved face is measured in.
A face ruled by a straight direction (a cylinder, an arc extrusion, an extruded spline or ogee) has two real lengths:
s along its profile and t along the extrusion. `face_grid` returns the profile edge at t = 0 as a dense polyline with
cumulative lengths, plus the extrusion's direction and length: the window then snaps by itself, at once (G01), and the
worker re-projects the chosen point on the true surface when the hole is drilled (hole.py drill_frame).
Cones, spheres and anything else are not ruled this way: the reply says so (`frame: null`, `reason`)."""
from common import V

DEFLECTION = 0.01      # mm: how far the polyline may sit inside the true curve
TRANSLATE_TOL = 1e-3   # mm: the far profile is the near one moved by the extrusion, to this
MAX_POINTS = 2000


def _key(p):
    return (round(p.x, 6), round(p.y, 6), round(p.z, 6))


def ruled_frame(face):
    """-> (frame, None) or (None, why). The frame's s counts from the profile's end that is lower in (x, y, z) order,
    and t from the profile edge that is lower in that order: one fixed rule, so the same board gives the same grid."""
    outer = face.OuterWire.Edges
    curved = [e for e in outer if e.Curve.TypeId != "Part::GeomLine"]
    if len(curved) != 2:
        return None, "its outline isn't two profile curves joined by straight sides"
    a, b = sorted(curved, key=lambda e: _key(e.CenterOfMass))
    if a.isClosed() or b.isClosed():
        return None, "a closed curve (a whole cylinder or cone) has no edge to count from"
    shift = b.CenterOfMass - a.CenterOfMass
    length_t = shift.Length
    if length_t < TRANSLATE_TOL or abs(a.Length - b.Length) > TRANSLATE_TOL * max(1.0, a.Length):
        return None, "its two ends aren't the same curve (a cone, sphere or slanted cut)"
    ends_b = [b.valueAt(b.FirstParameter), b.valueAt(b.LastParameter)]
    for end in (a.valueAt(a.FirstParameter), a.valueAt(a.LastParameter)):
        if min((end + shift - q).Length for q in ends_b) > TRANSLATE_TOL:
            return None, "its two ends aren't the same curve moved along a straight line"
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
    d = shift * (1.0 / length_t)
    return {"kind": "ruled", "t_dir": [d.x, d.y, d.z], "length_s": a.Length, "length_t": length_t,
            "profile": [[p.x, p.y, p.z] for p in pts], "cum": cum}, None


def face_grid(model, ref):
    """The reply fields for a hover on a curved face `ref` ({body, normal, point}): `frame` and, without one, `reason`."""
    _obj, face, _wanted = model.resolve_drill_face(ref)
    if face.Surface.__class__.__name__ == "Plane":
        return {"frame": None, "reason": "a flat face has the flat grid"}
    frame, why = ruled_frame(face)
    return {"frame": frame, "reason": why or ""}

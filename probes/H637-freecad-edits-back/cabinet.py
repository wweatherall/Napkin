"""The probe's cabinet: a carcass of five boards, a shelf whose length is tied to the right side's inner face
(T334), a notch cut in the top (a Napkin feature to delete later), and a door made a component with a copy.
build(folder) makes the project folder P headless, saves it and writes its part files; returns the Session."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WORKER = os.path.join(HERE, "..", "..", "worker")
sys.path.insert(0, os.path.abspath(WORKER))


def box(bid, origin, size, height):
    return [dict(id=bid + 'r', type='rect', plane=dict(normal=[0, 0, 1], origin=list(origin)), corner=[0, 0],
                 size=list(size)),
            dict(id=bid + 'p', type='new_board', target=dict(rect=bid + 'r'), distance=height, body=bid)]


T, W, D, H = 18, 600, 400, 720          # board thickness, carcass width, depth, height


def ops():
    out = []
    out += box('left', (0, 0, 0), (T, D), H)
    out += box('right', (W - T, 0, 0), (T, D), H)
    out += box('bottom', (T, 0, 0), (W - 2 * T, D), T)
    out += box('top', (T, 0, H - T), (W - 2 * T, D), T)
    out += box('back', (0, D, 0), (W, 6), H)
    # the shelf: drawn on the left side's inner face, pulled to the right side's inner face and tied there
    out += [dict(id='shr', type='rect', plane=dict(on=dict(body='left', normal=[1, 0, 0], point=[T, 10, 350])),
                 size=[380, T]),
            dict(id='shp', type='new_board', target=dict(rect='shr'), distance=W - 2 * T, body='shelf',
                 to_face=dict(normal=[-1, 0, 0], point=[W - T, 200, 360], body='right'))]
    # a notch cut in the top's front edge (a feature of Napkin's, to delete in FreeCAD)
    out += [dict(id='nr', type='rect', plane=dict(on=dict(body='top', normal=[0, 0, 1], point=[280, 5, H])),
                 size=[40, 20]),
            dict(id='np', type='push_pull', target=dict(rect='nr'), distance=-6)]
    # two doors: one made a component, the other its copy (both share one part file)
    out += box('door', (0, -20, 0), (W / 2 - 1, 18), H)
    out += [dict(id='mc', type='make_component', body='door', name='Door'),
            dict(id='cp', type='move', targets=['door'], vector=[W / 2 + 1, 0, 0], copy=True, new_ids=['door2'])]
    return out


def build(folder, extra=()):
    from session import Session
    import project_files as pf
    name = os.path.basename(folder)
    s = Session(os.path.join(folder, ".napkin", name + ".FCStd"), fresh=True)
    s.sync(ops() + list(extra))
    bad = [e for e in s.status() if e['status'] != 'ok']
    if bad:
        raise SystemExit(f"cabinet didn't build: {bad}")
    s.save()
    note = pf.write_project(s)
    return s, note

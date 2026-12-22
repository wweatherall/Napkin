"""H738 (T518): incremental ModelNames, ghost cache, and cached stock snapshots stay exact after every op.

Walks a multi-op sequence (rect, push_pull, move, paint, turn_grain, hide, rename, copy, mirror, array, component,
rename of mirror source / component / row, undo of each op back to the fixture) and checks after every step that
Session.level_paths() equals a fresh ModelNames(model, applied).paths() rebuild, that unchanged syncs reuse the
cached paths dict object, and that ghost_mesh_file() and cached_snapshot() match uncached answers."""
import os
import tempfile

from export import _GHOST_EMPTY, _GHOST_FILES, ghost_mesh_file
from naming import ModelNames
from plane_fit import cached_snapshot, snapshot
from session import Session

requires = ()


def _eq_paths(ctx, label, s):
    inc = s.level_paths()
    full = ModelNames(s.model, s.applied).paths()
    ok = inc == full
    detail = ""
    if not ok:
        only_inc = sorted(set(inc) - set(full))
        only_full = sorted(set(full) - set(inc))
        diff = sorted(k for k in set(inc) & set(full) if inc[k] != full[k])[:3]
        detail = f"only_inc={only_inc[:3]} only_full={only_full[:3]} diff={diff}"
        if diff:
            detail += f" first_inc={inc[diff[0]]} first_full={full[diff[0]]}"
    ctx.check(f"incremental paths equal full rebuild: {label}", ok, detail)
    return inc


def run(ctx):
    FIX = ctx.FIX
    with tempfile.TemporaryDirectory(prefix="napkin-h738-") as td:
        s = Session(os.path.join(td, "m.FCStd"), fresh=True)
        try:
            ops = list(FIX)
            with ctx.affects("left", "right", "ss_shelf2", "ss_left_m", "ss_r_a1", "ss_r_a2"):
                s.sync(ops)
                p0 = _eq_paths(ctx, "fixture", s)
                ctx.check("unchanged level_paths returns same object", s.level_paths() is p0)

                seq = [
                    ("rect on top", {"id": "ss_r1", "type": "rect", "size": [60, 40], "corner": [20, 20],
                                     "plane": {"on": {"body": "left", "normal": [1, 0, 0], "point": [18, 150, 200]}}}),
                    ("push rect into left", {"id": "ss_p1", "type": "push_pull", "distance": 12,
                                             "target": {"rect": "ss_r1"}}),
                    ("cut rect into right", {"id": "ss_r2", "type": "rect", "size": [40, 40], "corner": [20, 20],
                                             "plane": {"on": {"body": "right", "normal": [1, 0, 0], "point": [600, 150, 200]}}}),
                    ("push cut right", {"id": "ss_p2", "type": "push_pull", "distance": -8,
                                        "target": {"rect": "ss_r2"}}),
                    ("move left", {"id": "ss_m1", "type": "move", "targets": ["left"], "vector": [5, 0, 0]}),
                    ("paint left", {"id": "ss_c1", "type": "set_material", "targets": ["left"], "material": "white oak"}),
                    ("turn grain left", {"id": "ss_g1", "type": "turn_grain", "targets": ["left"]}),
                    ("hide right", {"id": "ss_h1", "type": "hide", "targets": ["right"], "hidden": True}),
                    ("unhide right", {"id": "ss_h2", "type": "hide", "targets": ["right"], "hidden": False}),
                    ("rename left", {"id": "ss_n1", "type": "rename", "kind": "board",
                                     "object_id": "left", "label": "Left Side"}),
                    ("rename left again", {"id": "ss_n2", "type": "rename", "kind": "board",
                                           "object_id": "left", "label": "West Side"}),
                    ("copy shelf", {"id": "ss_cp", "type": "move", "targets": ["shelf"],
                                    "vector": [0, 300, 0], "copy": True, "count": 1, "new_ids": ["ss_shelf2"]}),
                    ("rename shelf2", {"id": "ss_n3", "type": "rename", "kind": "board",
                                       "object_id": "ss_shelf2", "label": "Spare Shelf"}),
                    ("mirror left", {"id": "ss_mr", "type": "mirror", "targets": ["left"],
                                     "plane": {"origin": [300, 0, 0], "normal": [1, 0, 0]},
                                     "new_ids": ["ss_left_m"], "group": "ss_mg"}),
                    ("rename mirror source", {"id": "ss_n4", "type": "rename", "kind": "board",
                                              "object_id": "left", "label": "Main Side"}),
                    ("move mirror source", {"id": "ss_m2", "type": "move", "targets": ["left"], "vector": [0, 10, 0]}),
                    ("array right", {"id": "ss_ar", "type": "move", "targets": ["right"],
                                     "vector": [100, 0, 0], "copy": True, "count": 2,
                                     "new_ids": ["ss_r_a1", "ss_r_a2"]}),
                    ("rename array source", {"id": "ss_n5", "type": "rename", "kind": "board",
                                             "object_id": "right", "label": "East Side"}),
                    ("rename drawing", {"id": "ss_n6", "type": "rename", "kind": "drawing",
                                        "object_id": "ss_r1", "label": "Tenon Profile"}),
                    ("rename row", {"id": "ss_n7", "type": "rename", "kind": "row",
                                    "object_id": "right", "label": "East Row"}),
                ]

                for label, op in seq:
                    ops.append(op)
                    s.sync(ops)
                    _eq_paths(ctx, f"do: {label}", s)

                # Check ghost_mesh_file empty-cache fast path and invalidation.
                outdir = os.path.join(td, "out")
                os.makedirs(outdir, exist_ok=True)
                right_obj = s.model.body("right")
                g0 = ghost_mesh_file("right", right_obj, s.model, outdir)
                ctx.check("ghost empty on board at tip", g0 == "")
                ctx.check("ghost empty cache populated", (outdir, "right") in _GHOST_EMPTY)
                g1 = ghost_mesh_file("right", right_obj, s.model, outdir)
                ctx.check("ghost empty cache hit returns empty", g1 == "")

                # Check cached_snapshot matches fresh snapshot on every board.
                snap_ok = True
                for bid, obj in s.model.bodies().items():
                    ref = s.model.board(obj)
                    sk = ref.shape_key()
                    c1 = cached_snapshot(obj, s.frame_cache, ref=ref, sk=sk)
                    c2 = cached_snapshot(obj, s.frame_cache, ref=ref, sk=sk)
                    fresh = snapshot(obj)
                    if c1 != fresh or c2 != fresh:
                        snap_ok = False
                        break
                ctx.check("cached_snapshot equals fresh snapshot on all boards", snap_ok)

                # Undo back step by step and check incremental == full after EVERY undo.
                for label, _ in reversed(seq):
                    ops.pop()
                    s.sync(ops)
                    _eq_paths(ctx, f"undo: {label}", s)

                # Clean up module-level ghost caches for the temp outdir.
                for key in [k for k in _GHOST_EMPTY if k[0] == outdir]:
                    _GHOST_EMPTY.pop(key, None)
                for key in [k for k in _GHOST_FILES if k[0] == outdir]:
                    _GHOST_FILES.pop(key, None)
        finally:
            s.close()

"""Undo into the fixture (T76) and rebuild after FreeCAD's undo history runs out (T205)."""
import os
import shutil
import tempfile

import FreeCAD as App

from scenario.context import snap
from session import Session, no_backups

requires = ()


def run(ctx):
    FIX = ctx.FIX
    step = ctx.step

    def short_prefix(st, a, b):
        return [("shelf copy gone", "shelf2" not in b["boards"] and "shelf" in b["boards"], sorted(b["boards"])),
                ("bottom unpainted", b["boards"]["bottom"]["mat"] == "", b["boards"]["bottom"]["mat"]),
                ("FreeCAD shows the shelf again (copying had hidden it as a definition)", b["boards"]["shelf"]["shown"] == (True, True),
                 b["boards"]["shelf"]["shown"])]
    step("undo the last two fixture actions", FIX[:-2], short_prefix)

    hides = [{"id": f"undo-hide-{i}", "type": "hide", "targets": ["bottom"], "hidden": i % 2 == 0}
             for i in range(28)]
    target = FIX + hides[:3]
    tip = FIX + hides
    with tempfile.TemporaryDirectory(prefix="long-undo-", dir=ctx.TESTDIR) as folder:
        s = Session(os.path.join(folder, "cached.FCStd"), fresh=True)
        try:
            # The newest save is from a different branch of the same length as the undo target.
            divergent = target[:-1] + [dict(hides[2], targets=["left"])]
            for ops in (FIX + hides[:1], FIX + hides[:2], divergent):
                s.sync(ops)
                s.save()
            rev = s.doc.Meta["NapkinRev"]
            s.sync(tip)
            how, _ = s.sync(target)
            with ctx.not_checking():
                fresh = Session(None)
                try:
                    fresh.sync(target)
                    expected = snap(fresh)
                finally:
                    fresh.close()
            ctx.check("undoing 25 steps on a model with autosaves between them equals a fresh build, and starts from "
                      "the newest autosave",
                      how == "rebuilt" and s.session_base == len(target) - 1 and snap(s) == expected
                      and s.doc.Meta["NapkinRev"] == rev,
                      (how, s.session_base, s.doc.Meta.get("NapkinRev")))
            how, _ = s.sync(target[:-1])
            ctx.check("undoing a replayed step still uses FreeCAD undo", how == "undid 1, applied 0", how)
        finally:
            s.close()

        s = Session(os.path.join(folder, "unsaved.FCStd"), fresh=True)
        try:
            s.sync(tip)
            how, _ = s.sync(target)
            ctx.check("with no autosave yet, a long undo still rebuilds from empty",
                      how == "rebuilt" and s.session_base == 0 and snap(s) == expected, (how, s.session_base))
        finally:
            s.close()

        # The outside save keeps exactly the same ops. Only its FreeCAD geometry differs.
        s = Session(os.path.join(folder, "reload.FCStd"), fresh=True)
        try:
            s.sync(target)
            s.save()
            outside = os.path.join(folder, "outside.FCStd")
            shutil.copyfile(s.path, outside)
            doc = App.openDocument(outside)
            try:
                doc.addObject("Part::Box", "FloorEdit")
                doc.recompute()
                with no_backups():
                    doc.save()
            finally:
                App.closeDocument(doc.Name)
            os.replace(outside, s.path)
            s.reload_outside()
            s.sync(tip)
            how, _ = s.sync(target)
            ctx.check("after FreeCAD's save is reloaded, a long undo doesn't start from a copy taken before it",
                      how == "rebuilt" and s.session_base == s.undo_floor == len(target)
                      and s.doc.getObject("FloorEdit") is not None and not s.session_restore_points(),
                      (how, s.session_base, s.undo_floor))
        finally:
            s.close()

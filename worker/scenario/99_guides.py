"""I90: guides save and undo without touching FreeCAD's model or its undo stack."""
from pathlib import Path

from scenario.context import ok, snap
from session import Session

requires = ("90_mirrored_hole.py",)


def run(ctx):
    model_ops = ctx.FIX + ctx.actions["HOLE_L"]
    guide = {"id": "guide_line", "type": "guide", "point": [0, 50, 100], "direction": [0, 0, 1]}
    point = {"id": "guide_point", "type": "guide", "point": [0, 70, 100]}
    delete = {"id": "all_guides", "type": "delete_guides"}

    def checked(statuses, before, cut):
        s = ctx.S
        doc = s.doc
        undo_count = doc.UndoCount
        objects = tuple(o.Name for o in doc.Objects)
        outdir = Path(ctx.TESTDIR) / "guide-exports"
        boards, _ = s.export(outdir)
        with_guides = model_ops + [guide, point, delete]
        s.sync(with_guides)
        guides_boards, _ = s.export(outdir)
        checks = [
            ok(statuses, 2),
            ok(s.status(), 3),
            ("the preceding through-cut removed the intended volume",
             abs(before["boards"]["left"]["vol"] - cut["boards"]["left"]["vol"] - 30 * 30 * 18) < 0.1,
             cut["boards"]["left"]["vol"]),
            ("guide line, point, and deletion leave the native objects and exported boards alone",
             s.doc is doc and tuple(o.Name for o in doc.Objects) == objects and guides_boards == boards, guides_boards != boards),
            ("journal-only actions never count as native undo steps", doc.UndoCount == undo_count, doc.UndoCount),
        ]
        how, _ = s.sync(model_ops)
        checks.append(("taking the guides back keeps the cut without rebuilding",
                       how == "undid 0, applied 0" and s.doc is doc and doc.UndoCount == undo_count and snap(s) == cut, how))

        saved = Session(str(Path(ctx.TESTDIR) / "guides-reopen.FCStd"), fresh=True)
        try:
            saved.sync(with_guides)
            saved.save(outdir)
        finally:
            saved.close()
        reopened = Session(saved.path)
        try:
            reopened_doc = reopened.doc
            checks.append(("all three guide actions survive reopening",
                           [entry["op"] for entry in reopened.applied][-3:] == [guide, point, delete],
                           reopened.status()[-3:]))
            how, _ = reopened.sync(model_ops)
            checks.append(("taking back saved guides keeps the reopened cut and its GLB",
                           how == "undid 0, applied 0" and reopened.doc is reopened_doc and snap(reopened) == cut, how))
            reopened.save(outdir)
            glb = outdir / "model.glb"
            glb_saved_at = glb.stat().st_mtime_ns
            reopened.sync(model_ops + [guide])
            reopened.save(outdir)
            checks.append(("saving just a guide leaves the existing GLB untouched",
                           glb.stat().st_mtime_ns == glb_saved_at, glb.stat().st_mtime_ns))
        finally:
            reopened.close()
        return checks

    ctx.step("journal-only guides after a through-cut", model_ops, checked, affects={"right"})

"""T34, I46: Delete. A board leaves the FreeCAD file with everything only it used, unless a surviving link, mirror or
array still builds from it: then it stays, hidden (SSRole 'deleted'), until that goes too.

Auto-discovered `DeleteActions`: `remove_unneeded` removes dependencies before dependents so FreeCAD undo keeps
expression links. `Model.bodies()` excludes `SSRole=deleted` from picking metadata, GLB, drawings and cut lists.
When a row or assembly loses its anchor, the first survivor takes over in place."""


CONTRACT = {
    "type": "delete",
    "fields": {
        "targets": {"required": True, "kind": "[string]", "description": "Board IDs or stand-alone drawing op IDs."},
    },
    "refers_to": ["targets"],
    "creates": ["id"],
    "tool": "viewport/selection.gd",
}


class DeleteActions:
    def op_delete(self, op):
        targets = list(dict.fromkeys(op["targets"]))
        boards = self.bodies()
        drawings = [self.editable_drawing(t) for t in targets if t not in boards]
        self.forget_drawing_outlines(drawings)
        for drawing in drawings:
            self.doc.removeObject(drawing.Name)
        affected_groups = {}
        for t in targets:
            if t not in boards:
                continue
            obj = self.bodies().get(t)
            if obj is None:
                continue
            if self.is_array_member(obj):
                arr = obj.arr
                dfn = obj.LinkedObject
                heirs = self.delete_draft_member(obj, targets)
                if dfn is not None and getattr(dfn, "BodyId", "") == t:
                    survivors = sorted((o for b, o in self.bodies().items()
                                        if b not in targets and self.definition(o) is dfn), key=lambda o: o.BodyId)
                    if survivors:
                        dfn.BodyId = (heirs[0] if heirs else survivors[0]).BodyId
                if getattr(arr, "SSRole", "") == "deleted":
                    for group in list(arr.InList):
                        if getattr(group, "SSRole", "") == "assembly":
                            affected_groups[group.Name] = group
                            group.removeObject(arr)
                continue
            heirs = self.promote_row_sources(obj, targets)
            dfn = self.definition(obj)
            if dfn is not obj and getattr(dfn, "BodyId", "") == obj.BodyId:
                survivors = sorted((o for b, o in self.bodies().items()
                                    if b not in targets and self.definition(o) is dfn), key=lambda o: o.BodyId)
                if survivors:
                    dfn.BodyId = (heirs[0] if heirs else survivors[0]).BodyId
            for group in list(obj.InList):
                if getattr(group, "SSRole", "") == "assembly":
                    affected_groups[group.Name] = group
                    group.removeObject(obj)
            slot = self.row_slot(obj)
            if self.is_draft_row(slot):
                entries = self.draft_entries(slot)
                for e in entries:
                    if e.get("id") == obj.BodyId:
                        e["deleted"] = True
                        e["external"] = False
                        e["nudged"] = False
                        break
                self._set_draft_entries(slot, entries)
            obj.SSRole = "deleted"
        self.doc.recompute()
        for group in affected_groups.values():
            if self.assembly_pose(group) is not None:
                self.place_assembly(group)
        self.remove_unneeded()
        return targets

    def remove_unneeded(self):
        """Take every deleted board nothing else needs out of the document, with the objects only it used
        (features, a component's definition, a mirror's placed input, an array whose members are all gone)."""
        doomed = set()
        frontier = [o for o in self.doc.Objects if getattr(o, "SSRole", "") == "deleted"]
        while frontier:                                   # grow to a fixed point: removing one can free another
            grew = False
            for o in list(frontier):
                if o.Name in doomed or not self._free(o, doomed):
                    continue
                doomed.add(o.Name)
                grew = True
                frontier += [c for c in o.OutList if c.Name not in doomed and self._removable(c)]
            if not grew:
                break
        # What others depend on goes first, its dependents after. The other way round, FreeCAD 1.1.4's undo brings
        # the objects back but not their expression links (a through-hole would stop following its board, I24).
        while doomed:
            doomed = {n for n in doomed if self.doc.getObject(n) is not None}   # a Part takes its Origin with it
            if not doomed:
                break
            ready = [n for n in doomed if not any(d.Name in doomed for d in self.doc.getObject(n).OutList if d.Name != n)]
            for n in ready or list(doomed):
                self.doc.removeObject(n)
                doomed.discard(n)

    @staticmethod
    def _removable(o):
        """Living boards, assemblies, native rows and document folders are never removed with something else."""
        return (o.TypeId != "App::DocumentObjectGroup"
                and getattr(o, "SSRole", "") not in ("body", "assembly", "pattern-host")
                and not (getattr(o, "SSRole", "") == "array" and getattr(o, "SSArrayKind", "") in ("linear", "ortho", "point", "polar", "polar_link")))

    @staticmethod
    def _free(o, doomed):
        """Nothing outside what's being removed uses `o` (folders don't count: they only list it)."""
        return all(d.Name in doomed or d is o or d.TypeId == "App::DocumentObjectGroup" for d in o.InList)

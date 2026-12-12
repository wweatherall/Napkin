"""T34, I46: Delete. A board leaves the FreeCAD file with everything only it used, unless a surviving link, mirror or
array still builds from it: then it stays, hidden (SSRole 'deleted'), until that goes too.

Auto-discovered `DeleteActions`: `remove_unneeded` removes dependencies before dependents so FreeCAD undo keeps
expression links. `Model.bodies()` excludes `SSRole=deleted` from picking metadata, GLB, drawings and cut lists.
When a row or assembly loses its anchor, the first survivor takes over in place.

Each board kind names its own method in `board_kinds.DELETE_PLANS` (H495)."""
from board_kinds import is_deleted, is_folder, is_living_holder, row_answers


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
        left = {}   # the assemblies that lost something, by name
        for t in targets:
            obj = self.bodies().get(t) if t in boards else None
            if obj is not None:
                ref = self.board(obj)
                left.update(getattr(self, ref.delete_plan)(ref, targets))
        self.doc.recompute()
        for group in left.values():
            if self.assembly_pose(group) is not None:
                self.place_assembly(group)
        self.remove_unneeded()
        return targets

    def _delete_board(self, ref, targets):
        """A board that is its own object: hand on what it was the source of, then mark it deleted. Returns the
        assemblies it left, by name."""
        obj = ref.obj
        heirs = self.promote_row_sources(obj, targets)
        self._hand_on_definition(obj, self.definition(obj), heirs, targets)
        left = self._leave_assemblies(ref)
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
        return left

    def _delete_station(self, ref, targets):
        """A copy in a native row: its row drops it, and leaves its assemblies if that was the last one. Returns
        those assemblies, by name."""
        obj, arr = ref.obj, ref.row
        dfn = obj.LinkedObject
        heirs = self.delete_draft_member(obj, targets)
        self._hand_on_definition(obj, dfn, heirs, targets)
        return self._leave_assemblies(self.board(arr)) if is_deleted(arr) else {}

    def _hand_on_definition(self, obj, dfn, heirs, targets):
        """A definition named after the deleted board takes the name of its heir, or of the first board still using it."""
        if dfn is None or dfn is obj or getattr(dfn, "BodyId", "") != obj.BodyId:
            return
        survivors = sorted((o for b, o in self.bodies().items()
                            if b not in targets and self.definition(o) is dfn), key=lambda o: o.BodyId)
        if survivors:
            dfn.BodyId = (heirs[0] if heirs else survivors[0]).BodyId

    @staticmethod
    def _leave_assemblies(ref):
        assemblies = ref.assemblies
        for group in assemblies:
            group.removeObject(ref.obj)
        return {group.Name: group for group in assemblies}

    def remove_unneeded(self):
        """Take every deleted board nothing else needs out of the document, with the objects only it used
        (features, a component's definition, a mirror's placed input, an array whose members are all gone)."""
        doomed = set()
        frontier = [o for o in self.doc.Objects if is_deleted(o)]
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
        return not (is_folder(o) or is_living_holder(o) or row_answers(o).native)

    @staticmethod
    def _free(o, doomed):
        """Nothing outside what's being removed uses `o` (folders don't count: they only list it)."""
        return all(d.Name in doomed or d is o or is_folder(d) for d in o.InList)

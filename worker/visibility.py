"""Hide and unhide (T28, I37): SketchUp-style hiding, kept as a board property so it is undoable and saved.

Auto-discovered `VisibilityActions`: FreeCAD's undo restores `SSHidden` but not `Visibility`, so ops never set a
board's `Visibility` directly; `Session.sync` calls `show_as_hidden()` after every change. Older files get `SSHidden`
on open via `add_hidden_props` (outside any transaction)."""
from common import OpError, add_props

CONTRACT = {
    "type": "hide",
    "fields": {
        "targets": {"required": True, "kind": "[string]"},
        "hidden": {"required": False, "kind": "bool", "default": True},
    },
    "refers_to": ["targets"],
    "creates": ["id"],
    "tool": "viewport/selection.gd",
}


class VisibilityActions:
    """Part of Model (model.py): works through self on the FreeCAD document.

    A hidden board has SSHidden = True. FreeCAD's undo takes SSHidden back but not Visibility (FreeCAD doesn't
    record Visibility in its transactions), so Visibility is never set by an op: show_as_hidden() works it out
    from SSHidden after every sync, and the saved file then shows exactly the boards that aren't hidden."""

    def op_hide(self, op):
        hidden = bool(op.get("hidden", True))
        for t in op["targets"]:
            obj = self.body(t)
            if not hasattr(obj, "SSHidden"):
                raise OpError(f"'{t}' can't be hidden (the file was made before hiding existed; reopen it)", about=[t])
            obj.SSHidden = hidden
        return list(op["targets"])

    def add_hidden_props(self):
        """Boards from files saved before T28 get SSHidden. Call outside any transaction (on opening a file)."""
        for obj in self.bodies().values():
            if self.is_array_member(obj):
                continue
            # PropertiesList, not hasattr: an App::Link answers for its source's properties.
            if "SSHidden" not in obj.PropertiesList:
                add_props(obj, SSHidden=False)

    def sync_draft_visibility(self):
        """Sync each Draft Link Array's VisibilityList from SSMembers inside the current transaction (H317)."""
        for obj in self.doc.Objects:
            if not self.is_draft_row(obj) or self.is_linear_row(obj):
                continue
            slots = self.draft_active_slots(obj)
            old_vis = list(getattr(obj, "VisibilityList", ()))
            for slot_idx, entry in slots:
                if "parts" in entry:
                    vis = (not entry.get("external") and not entry.get("deleted") and not entry.get("solid_consumed")
                           and any(not p.get("hidden") and not p.get("deleted") and not p.get("solid_consumed") for p in entry["parts"]))
                else:
                    vis = not entry.get("hidden") and not entry.get("external") and not entry.get("deleted") and not entry.get("solid_consumed")
                prev = old_vis[slot_idx] if slot_idx < len(old_vis) else True
                if prev != vis:
                    try:
                        obj.setElementVisible(str(slot_idx), vis)
                    except Exception:
                        pass

    def show_as_hidden(self):
        """Each board's Visibility from SSHidden (a board without it is shown). Never mutates transactional properties."""
        for obj in self.doc.Objects:
            role = getattr(obj, "SSRole", "")
            if role in ("body", "deleted"):
                want = role == "body" and not bool(getattr(obj, "SSHidden", False))
                tip = self.outside_tip(obj) if obj.TypeId == "App::Link" else None
                scope = getattr(obj, "SSOutsideScope", None)
                self.show_outside_result(obj, tip, want and (scope is None or self.is_linear_row(scope)))
            elif role == "assembly" and getattr(obj, "SSKind", "") == "component":
                tip = self.outside_tip(obj)
                if tip is not None:
                    self.show_outside_result(obj, tip, any(
                        not o.SSHidden for o in self.assembly_members(obj)))
                elif obj.getParentGeoFeatureGroup() is None:
                    obj.Visibility = True
            elif role == "pattern-host":
                lp = next((f for f in getattr(obj, "Group", ()) if self.is_linear_row(f)), None)
                if lp is not None:
                    any_vis = any(not e.get("hidden") and not e.get("deleted") and not e.get("solid_consumed") and not e.get("external")
                                  for _, e in self.draft_active_slots(lp))
                    self.show_outside_result(obj, self.outside_tip(lp), any_vis)
            elif role == "array" and self.is_draft_row(obj) and not self.is_linear_row(obj):
                base = getattr(obj, "Base", None)
                if base is not None and base.Visibility:
                    base.Visibility = False
                slots = self.draft_active_slots(obj)
                any_vis = any(
                    (not e.get("external") and not e.get("deleted") and not e.get("solid_consumed")
                     and (any(not p.get("hidden") and not p.get("deleted") and not p.get("solid_consumed") for p in e["parts"])
                          if "parts" in e else not e.get("hidden")))
                    for _, e in slots
                )
                self.show_outside_result(obj, self.outside_tip(obj), any_vis)

    def show_outside_result(self, source, tip, visible):
        want = visible and tip is None
        if source.Visibility != want:
            source.Visibility = want
        while tip is not None and getattr(tip, "SSRole", "") == "outside-feature":
            if tip.Visibility != visible:
                tip.Visibility = visible
            visible = False
            tip = self.outside_base(tip)

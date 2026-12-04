"""Assemblies use a native placement shared by their members (T20, A47).

The document group owns the placement object and lists the members. A separate
placement avoids a group-to-member expression cycle and App::Part's link scope.
In a row of assemblies, the anchor's array holds the top-level position and gap.
"""
from hashlib import sha256
import FreeCAD as App
from common import OpError, V, add_props, unit
from naming import set_label

CONTRACT = {
    "type": "make_assembly",
    "fields": {
        "targets": {"required": True, "kind": "[string]"},
        "new_id": {"required": True, "kind": "string"},
        "name": {"required": False, "kind": "string"},
        "box": {"required": False, "kind": "bool", "default": False},
    },
    "refers_to": ["targets"],
    "creates": ["id", "new_id"],
    "tool": "viewport/selection.gd",
}


class AssemblyActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    def arrays_of(self, obj):
        """The arrays that move with a board: its own (a copy in a row), or every row copied from it (the original)."""
        name = getattr(obj, "SSArray", "")
        if name:
            arr = self.doc.getObject(name)
            return [a for a in self.doc.Objects if getattr(a, "SSRole", "") == "array" and a.SSSource == arr.SSSource]
        return [a for a in self.doc.Objects if getattr(a, "SSRole", "") == "array" and a.SSSource == getattr(obj, "BodyId", None)]

    def board_position(self, obj):
        path = "Base" if self.is_mirror(obj) else "Placement.Base"
        return self.motion_value(obj, path)

    def assembly_pose(self, assembly):
        return getattr(assembly, "SSPose", None)

    @staticmethod
    def assembly_members(assembly):
        return [o for o in assembly.Group if getattr(o, "SSRole", "") == "body"]

    @staticmethod
    def follows_motion(obj, holder):
        return holder is not None and any(
            path.lstrip(".").startswith(("Placement.Base.", "Base."))
            and holder.Name + "." in expression for path, expression in obj.ExpressionEngine)

    def clear_motion(self, obj, path, holder):
        if self.follows_motion(obj, holder):
            value = self.motion_value(obj, path)
            for prop, _ in self.motion_paths(path):
                obj.setExpression(prop, None)
            self.set_motion(obj, path, value)

    def follow_assembly(self, obj, path, pose):
        offset = self.motion_value(obj, path) - pose.Placement.Base
        if not hasattr(obj, "SSAssemblyOffset"):
            add_props(obj, SSAssemblyOffset=V())
        obj.SSAssemblyOffset = offset
        for prop, c in self.motion_paths(path):
            world = f"{pose.Name}.Placement.Base.{c} / 1 mm + SSAssemblyOffset.{c}"
            obj.setExpression(prop, f"({world}) * 1 mm" if path == "Placement.Base" else world)

    def bind_row_to_assembly(self, arr, assembly):
        pose = self.assembly_pose(assembly)
        if pose is not None and not hasattr(arr, "Origin") and arr not in pose.OutListRecursive:
            self.follow_assembly(arr, "Placement.Base", pose)

    def bind_assembly_member(self, obj, assembly):
        pose = self.assembly_pose(assembly)
        if pose is None or self.row_slot(obj) is not None:
            return
        if pose.ExpressionEngine and getattr(assembly, "SSAnchor", "") == obj.BodyId:
            return  # the pose still follows this member until its anchor is rebound
        arrays = [a for a in self.arrays_of(obj) if a.SSSource == obj.BodyId]
        if arrays:
            for arr in arrays:
                if not self.follows_motion(arr, arrays[0]):
                    self.bind_row_to_assembly(arr, assembly)
            if not self.is_mirror(obj):
                return
        if not self.is_mirror(obj):
            self.follow_assembly(obj, "Placement.Base", pose)
            return
        src = self.mirror_source(obj)
        if self.assembly_of(src) is assembly or getattr(src, "SSRole", "") in ("source", "deleted"):
            self.follow_assembly(obj, "Base", pose)
            # Hidden mirror inputs may be nested. They translate with the plane,
            # so the reflection advances exactly as far as the visible assembly.
            while getattr(src, "SSRole", "") in ("source", "deleted"):
                if not self.is_mirror(src):
                    self.follow_assembly(src, "Placement.Base", pose)
                    break
                self.follow_assembly(src, "Base", pose)
                src = self.mirror_source(src)

    def place_assembly(self, assembly, anchor_id=""):
        """Set the assembly frame at its anchor, deriving each offset from the current geometry."""
        members = self.assembly_members(assembly)
        if not members:
            return
        anchor_id = anchor_id or getattr(assembly, "SSAnchor", "")
        anchor = next((o for o in members if o.BodyId == anchor_id), members[0])
        pose = self.assembly_pose(assembly)
        if pose is None:
            pose = self.doc.addObject("App::Placement", "AssemblyPosition")
            pose.Label = assembly.Label + " position"
            add_props(pose, SSRole="assembly-placement")
            assembly.addProperty("App::PropertyLink", "SSPose", "Napkin")
            assembly.SSPose = pose
            add_props(assembly, SSAnchor=anchor.BodyId, SSParentArray="")
        else:
            assembly.SSAnchor = anchor.BodyId
        position = self.board_position(anchor)
        for c in "xyz":
            pose.setExpression(f"Placement.Base.{c}", None)
        self.set_motion(pose, "Placement.Base", position)
        parent = self.doc.getObject(assembly.SSParentArray) if assembly.SSParentArray else None
        slot = self.row_slot(anchor)
        if parent is not None:
            self.follow_assembly(pose, "Placement.Base", parent)
        elif slot is not None and self.assembly_of(self.body(slot.SSSource)) is not assembly:
            path = "Base" if self.is_mirror(anchor) else "Placement.Base"
            for c in "xyz":
                value = f"{anchor.Name}.{path}.{c}"
                pose.setExpression(f"Placement.Base.{c}", f"{value} * 1 mm" if path == "Base" else value)
        for obj in members:
            self.bind_assembly_member(obj, assembly)

    def place_assembly_in_row(self, assembly, arrays):
        anchor = getattr(assembly, "SSAnchor", "")
        master = next((arr for arr in arrays if arr.SSSource == anchor), arrays[0])
        for arr in arrays:
            if arr is master:
                continue
            arr.setExpression("Count", f"{master.Name}.Count")
            for prop in ("Step", "Span"):
                for c in "xyz":
                    arr.setExpression(f"{prop}.{c}", f"{master.Name}.{prop}.{c}")
        pose = self.assembly_pose(assembly)
        if pose is None or assembly.SSParentArray:
            return
        if pose.ExpressionEngine:
            source = self.body(master.SSSource)
            if master not in pose.OutListRecursive or not self.follows_motion(pose, source):
                return
            self.clear_motion(pose, "Placement.Base", source)
        self.clear_motion(master, "Placement.Base", pose)
        assembly.SSParentArray = master.Name
        self.follow_assembly(pose, "Placement.Base", master)

    def release_assembly_row(self, assembly, arr):
        if getattr(assembly, "SSParentArray", "") == arr.Name:
            self.clear_motion(self.assembly_pose(assembly), "Placement.Base", arr)
            assembly.SSParentArray = ""

    def op_make_assembly(self, op):
        """Keep FreeCAD's group tree and store one native position for its members."""
        aid = op["new_id"]
        if aid in self.assemblies():
            raise OpError(f"assembly '{aid}' already exists", about=[aid])
        members = [self.body(t) for t in op["targets"]]
        for obj in members:
            if self.assembly_of(obj) is not None:
                raise OpError(f"'{obj.BodyId}' is already in an assembly", about=[obj.BodyId])
        g = self.doc.addObject("App::DocumentObjectGroup", "Assembly")
        g.Label = op.get("name", aid)
        add_props(g, SSRole="assembly", AssemblyId=aid)
        for obj in members:
            for other in obj.InList:
                if other.TypeId == "App::DocumentObjectGroup":
                    other.removeObject(obj)
            g.addObject(obj)
        if members:
            def nearest_corner(obj):
                box = self.world_shape(obj).BoundBox
                return sum(min(x * x, y * y) for x, y in
                           ((box.XMin, box.XMax), (box.YMin, box.YMax), (box.ZMin, box.ZMax)))
            anchor = min(members, key=nearest_corner) if op.get("box") else members[0]
            self.place_assembly(g, anchor.BodyId)
        return list(op["targets"])

    @staticmethod
    def linked_pull_id(kind, piece, anchor):
        """Derive replay-stable IDs without depending on discovery order or internal FreeCAD names."""
        digest = sha256(f"{len(piece)}:{piece}{anchor}".encode()).hexdigest()[:32]
        return f"linked_{kind}_{digest}"

    def pulled_pieces(self, board):
        group = self.assembly_of(board)
        if group is None:
            return []
        return [piece for piece in self.assembly_members(group)
                if getattr(piece, "SSPulledFrom", "") == board.BodyId]

    def attach_linked_pull(self, source, piece, siblings, group, name, assembly_id):
        """A50: share the new piece's features and place one link in each board's own frame."""
        if assembly_id and assembly_id not in self.assemblies():
            raise OpError(f"unknown assembly '{assembly_id}'", about=[assembly_id])
        relative = source.Placement.inverse().multiply(piece.Placement)
        primary = self.as_component(piece)
        changed = []
        for anchor in [source, *siblings]:
            original = anchor == source
            if original:
                link = primary
                aid = group or assembly_id
                assembly = self.assemblies().get(assembly_id)
            else:
                bid = self.linked_pull_id("piece", primary.BodyId, anchor.BodyId)
                if bid in self.bodies():
                    raise OpError(f"body id '{bid}' already exists", about=[bid])
                link = self.new_link(primary.LinkedObject, bid, anchor.Placement.multiply(relative))
                set_label(link, primary.Label)
                aid = self.linked_pull_id("assembly", primary.BodyId, anchor.BodyId)
                assembly = self.assembly_of(anchor)
            add_props(link, SSPulledFrom=anchor.BodyId)
            if assembly is None:
                self.op_make_assembly({"targets": [anchor.BodyId, link.BodyId], "new_id": aid, "name": name or aid})
                assembly = self.assembly_of(anchor)
            else:
                assembly.addObject(link)
                self.bind_assembly_member(link, assembly)
            # The original's assembly goes under the row in FreeCAD's Napkin level paths.
            # Each slot assembly follows its own anchor, including its individual nudge.
            if getattr(assembly, "SSAnchor", "") == anchor.BodyId and not assembly.SSParentArray:
                master = next((row for row in self.arrays_of(anchor)
                               if row.SSSource == anchor.BodyId and not hasattr(row, "Origin")), None)
                if master is not None:
                    self.place_assembly_in_row(assembly, [master])
            changed.extend((anchor.BodyId, link.BodyId))
        return changed

    def copy_into_assembly(self, bid, aid, made, home, source):
        """A copy of a board in a wholly copied assembly goes into that copy's new assembly (I47), not the old one."""
        g, anchor, copies = made.get(aid, (None, "", {}))
        if g is None:
            if aid in self.assemblies():
                raise OpError(f"assembly '{aid}' already exists", about=[aid])
            g = self.doc.addObject("App::DocumentObjectGroup", "Assembly")
            g.Label = aid
            add_props(g, SSRole="assembly", AssemblyId=aid)
        obj = self.body(bid)
        original = self.assemblies()[home]
        copies[source] = obj
        made[aid] = (g, bid if getattr(original, "SSAnchor", "") == source else anchor, copies)
        old = self.assembly_pose(original)
        self.clear_motion(obj, "Base" if self.is_mirror(obj) else "Placement.Base", old)
        for other in obj.InList:
            if other.TypeId == "App::DocumentObjectGroup" and getattr(other, "SSRole", "") == "assembly":
                other.removeObject(obj)
        g.addObject(obj)

    def finish_assembly_copy(self, assembly, anchor, copies):
        for source, link in copies.items():
            parent = getattr(self.body(source), "SSPulledFrom", "")
            if parent in copies:
                add_props(link, SSPulledFrom=copies[parent].BodyId)
        self.place_assembly(assembly, anchor)

    def move_assembly(self, g, vecv):
        """Move everything in an assembly by vecv. Each real board moves once (a flipped board's hidden original
        moves by the reflected vector); each mirror's plane shifts by what keeps its image moving with the rest."""
        return self.move_members(self.assembly_members(g), vecv)

    def shift_group_member(self, obj, path, amount, pose):
        if self.follows_motion(obj, pose):
            obj.SSAssemblyOffset = obj.SSAssemblyOffset + amount
        else:
            self.set_motion(obj, path, self.motion_value(obj, path) + amount)

    def move_members(self, members, vecv, allow_external=False):
        if not members:
            return []
        groups = {g.Name: g for o in members if (g := self.assembly_of(o)) is not None}
        poses = {g.Name: self.assembly_pose(g) for g in groups.values()}
        names = {o.Name for o in members}
        whole = {name for name, pose in poses.items() if pose is not None and not pose.ExpressionEngine
                 and all(o.Name in names for o in self.assembly_members(groups[name]))}
        moving_poses = [poses[name] for name in whole]
        motion_holders = {arr.Name: arr for o in members for arr in self.arrays_of(o)}
        holders = [*moving_poses, *motion_holders.values()]
        holders += [pose for pose in poses.values() if pose is not None and
                    any(holder in pose.OutListRecursive for holder in holders)]

        def follows_moving_holder(obj):
            return any(self.follows_motion(obj, holder) for holder in holders if holder is not obj)

        for arr in motion_holders.values():
            if follows_moving_holder(arr):
                continue
            if hasattr(arr, "Origin"):
                self.set_row_position(arr, self.row_position(arr) + vecv)
            else:
                src = self.body(arr.SSSource)
                self.shift_group_member(arr, "Placement.Base", vecv, self.assembly_pose(self.assembly_of(src)))

        # Array mirrors and mirrors whose whole assembly is moving already follow their holder.
        mirrors = [o for o in members if self.is_mirror(o) and self.row_slot(o) is None
                   and not follows_moving_holder(o)]
        refl = lambda v, n: v - n * (2 * v.dot(n))
        moves = {o.Name: vecv for o in members}
        hidden = []
        for o in mirrors:
            src = self.mirror_source(o)
            if (allow_external or getattr(o, "Replaced", False)) and src.Name not in moves:
                moves[src.Name] = refl(moves[o.Name], unit(o.Normal))
                hidden.append(src)
                if self.is_mirror(src):
                    mirrors.append(src)
                elif self.row_slot(src) is not None:
                    self.detach_array_member(src)
        for o in mirrors:
            src = self.mirror_source(o)
            if src.Name not in moves:
                raise OpError(f"'{o.BodyId}' mirrors a board outside its assembly: move them separately", about=[o.BodyId])
            n = unit(o.Normal)
            rest = moves[o.Name] - refl(moves[src.Name], n)
            along = rest.dot(n)
            if (rest - n * along).Length > 1e-6:
                raise OpError(f"'{o.BodyId}' can't move with the rest: its original moves another way", about=[o.BodyId])
            self.shift_group_member(o, "Base", n * (along / 2), self.assembly_pose(self.assembly_of(o)))
        for o in members + hidden:
            if self.is_mirror(o) or o in members and (self.row_slot(o) is not None or follows_moving_holder(o)):
                continue
            self.shift_group_member(o, "Placement.Base", moves[o.Name], self.assembly_pose(self.assembly_of(o)))
        for pose in moving_poses:
            self.shift(pose, vecv)

        # An individually moved anchor keeps its zero offset. Rebase after the
        # movement is evaluated so all other members keep their actual locations.
        rebased = [g for name, g in groups.items() if name not in whole and poses[name] is not None
                   and not poses[name].ExpressionEngine and getattr(g, "SSAnchor", "") in {o.BodyId for o in members}]
        if rebased:
            self.doc.recompute()
            for group in rebased:
                self.place_assembly(group)
        return list(dict.fromkeys(o.BodyId for o in members + hidden if getattr(o, "SSRole", "") == "body"))

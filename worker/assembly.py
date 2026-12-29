"""Assemblies use a native placement shared by their members (T20, A47).

The document group owns the placement object and lists the members. A separate
placement avoids a group-to-member expression cycle and App::Part's link scope.
A group that's repeated becomes an App::Part (`repeatable`), the groups in it Parts inside that one, and its row one
Draft array of the Part (rows.py). A group that holds a row is copied once per step instead: linked copies, no array.
"""
from hashlib import sha256
import json
import FreeCAD as App
from board_kinds import (is_array_assembly, is_component, is_row, linear_row_of, mirror_plane_of, outside_dependents,
                         repeated_by, row_answers, row_host)
from common import TOL, OpError, V, add_props, unit
from naming import set_label

CONTRACTS = [
    {
        "type": "make_assembly",
        "fields": {
            "targets": {"required": True, "kind": "[string]"},
            "new_id": {"required": True, "kind": "string"},
            "name": {"required": False, "kind": "string"},
            "assembly": {"required": False, "kind": "string", "description": "The open group to put the new group in."},
            "box": {"required": False, "kind": "bool", "default": False},
        },
        "refers_to": ["targets", "assembly"],
        "creates": ["id", "new_id"],
        "tool": "viewport/selection.gd",
    },
    {
        "type": "ungroup",
        "fields": {
            "targets": {"required": True, "kind": "[string]",
                        "description": "Boards that leave their assembly; a board's row leaves with it."},
            "apart": {"required": False, "kind": "[string]",
                      "description": "Groups taken apart whole: a pair, row or group in one comes out as it is."},
        },
        "refers_to": ["targets", "apart"],
        "creates": ["id"],
        "tool": "viewport/selection.gd",
    },
]
MIRROR_STAYS = "a mirror group stays together: delete the mirror instead"
_FIXED_TYPES = ("App::Origin", "App::Line", "App::Plane", "App::Point")
_DERIVED_TYPES = ("Part::Cut", "Part::MultiFuse", "Part::Compound", "Part::Extrusion",
                  "PartDesign::Pad", "PartDesign::Pocket", "PartDesign::FeaturePython")


class AssemblyActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    def arrays_of(self, obj):
        """The arrays that move with a board: its own (a copy in a row), or every row copied from it (the original)."""
        outside = getattr(obj, "SSOutsideScope", None)
        if is_row(outside):
            return [outside]
        name = getattr(obj, "SSArray", "")
        if name:
            arr = self.doc.getObject(name)
            return [a for a in self.doc.Objects if is_row(a) and a.SSSource == arr.SSSource]
        return [a for a in self.doc.Objects if is_row(a) and a.SSSource == getattr(obj, "BodyId", None)]

    def board_position(self, obj):
        return self.motion_value(obj, self.board(obj).motion_path)

    def assembly_pose(self, assembly):
        return getattr(assembly, "SSPose", None)

    def assembly_members(self, assembly):
        out = []
        for o in assembly.Group:
            role = getattr(o, "SSRole", "")
            if role == "body":
                out.append(o)
            elif is_row(o):
                out.extend(self.draft_row_members(o))
            elif role == "pattern-host":
                lp = linear_row_of(o)
                if lp is not None:
                    out.extend(self.draft_row_members(lp))
        extra = getattr(assembly, "SSExtraMembers", "")
        if extra:
            boards = self.bodies()
            for bid in extra.split(","):
                if bid and bid in boards:
                    out.append(boards[bid])
        return out

    def assembly_leaf_members(self, assembly):
        for obj in assembly.Group:
            role = getattr(obj, "SSRole", "")
            if role == "body":
                yield obj
            elif is_row(obj):
                yield from self.draft_row_members(obj)
            elif role == "pattern-host":
                lp = linear_row_of(obj)
                if lp is not None:
                    yield from self.draft_row_members(lp)
            elif role == "assembly":
                yield from self.assembly_leaf_members(obj)
        extra = getattr(assembly, "SSExtraMembers", "")
        if extra:
            boards = self.bodies()
            for bid in extra.split(","):
                if bid and bid in boards:
                    yield boards[bid]

    def is_pulled_component(self, assembly):
        if getattr(assembly, "SSKind", "") == "mirror":
            return False
        members = self.assembly_members(assembly)
        ids = {o.BodyId for o in members}
        return len(ids) > 1 and (getattr(assembly, "SSPulledPiece", "") in ids
                                 or any(getattr(o, "SSPulledFrom", "") in ids for o in members))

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
        target = row_host(arr)
        if pose is not None and target is not None and target not in pose.OutListRecursive:
            self.follow_assembly(target, "Placement.Base", pose)

    def bind_assembly_member(self, obj, assembly):
        pose = self.assembly_pose(assembly)
        if pose is None or self.row_slot(obj) is not None or self.face_support(obj) is not None:
            return
        ref = self.board(obj)
        if ref.is_station:
            self.bind_row_to_assembly(obj.arr, assembly)
            return
        if pose.ExpressionEngine and getattr(assembly, "SSAnchor", "") == obj.BodyId:
            return  # the pose still follows this member until its anchor is rebound
        arrays = [a for a in self.arrays_of(obj) if a.SSSource == obj.BodyId]
        if arrays:
            for arr in arrays:
                if not self.follows_motion(arr, arrays[0]):
                    self.bind_row_to_assembly(arr, assembly)
            if not ref.is_mirror:
                return
        if not ref.is_mirror:
            self.follow_assembly(obj, "Placement.Base", pose)
            return
        src = ref.mirror_source
        if self.assembly_of(src) is assembly or getattr(src, "SSRole", "") in ("source", "deleted"):
            self.follow_assembly(obj, "Base", pose)
            # Hidden mirror inputs may be nested. They translate with the plane,
            # so the reflection advances exactly as far as the visible assembly.
            while getattr(src, "SSRole", "") in ("source", "deleted"):
                sref = self.board(src)
                if not sref.is_mirror:
                    self.follow_assembly(src, "Placement.Base", pose)
                    break
                self.follow_assembly(src, "Base", pose)
                src = sref.mirror_source

    def place_assembly(self, assembly, anchor_id=""):
        """Set the assembly frame at its anchor, deriving each offset from the current geometry."""
        members = self.assembly_members(assembly)
        leaf_members = list(self.assembly_leaf_members(assembly))
        if not leaf_members:
            return
        anchor_id = anchor_id or getattr(assembly, "SSAnchor", "")
        anchor = next((o for o in leaf_members if o.BodyId == anchor_id), leaf_members[0])
        pose = self.assembly_pose(assembly)
        if pose is None:
            pose = self.doc.addObject("App::Placement", "AssemblyPosition")
            pose.Label = assembly.Label + " position"
            add_props(pose, SSRole="assembly-placement")
            assembly.addProperty("App::PropertyLink", "SSPose", "Napkin")
            assembly.SSPose = pose
            add_props(assembly, SSAnchor=anchor.BodyId)
        else:
            assembly.SSAnchor = anchor.BodyId
        position = self.board_position(anchor)
        for c in "xyz":
            pose.setExpression(f"Placement.Base.{c}", None)
        self.set_motion(pose, "Placement.Base", position)
        slot = self.row_slot(anchor)
        if slot is not None and self.assembly_of(self.body(slot.SSSource)) is not assembly:
            path = self.board(anchor).motion_path
            for c in "xyz":
                value = f"{anchor.Name}.{path}.{c}"
                pose.setExpression(f"Placement.Base.{c}", f"{value} * 1 mm" if path == "Base" else value)
        for obj in members:
            self.bind_assembly_member(obj, assembly)
        for sub in assembly.Group:
            if getattr(sub, "SSRole", "") == "assembly":
                sub_pose = self.assembly_pose(sub)
                if sub_pose is not None and sub_pose is not pose:
                    self.follow_assembly(sub_pose, "Placement.Base", pose)

    def _group_parent(self, aid, selected):
        parent = self.assemblies().get(aid)
        if parent is None:
            raise OpError(f"group '{aid}' no longer exists", about=[aid])
        if getattr(parent, "SSKind", "") == "mirror":
            raise OpError(MIRROR_STAYS, about=[aid])
        leaves = {o.BodyId: o for o in self.assembly_leaf_members(parent)}
        families = {self.definition(o).Name for o in leaves.values()}
        if is_array_assembly(parent) or any(
                bid not in leaves and self.definition(o).Name in families and self.assembly_of(o) is not None
                for bid, o in self.bodies().items()):
            raise OpError("Can't group here because the other linked groups wouldn't change", about=[aid])
        if not selected <= leaves.keys():
            raise OpError("Select boards inside the open group", about=[aid])
        sources = self.row_sources()
        rows = {self.row_of(leaves[bid], sources) for bid in selected} - {""}
        if any(bid not in selected and self.row_of(o, sources) in rows for bid, o in leaves.items()):
            raise OpError("Select the whole row to group it", about=[aid])
        return parent

    def _nest_group(self, group, parent):
        if group not in parent.Group:
            parent.addObject(group)
        pose, outer = self.assembly_pose(group), self.assembly_pose(parent)
        if pose is not None and outer is not None:
            self.follow_assembly(pose, "Placement.Base", outer)

    def op_make_assembly(self, op):
        """Keep FreeCAD's group tree and store one native position for its members."""
        aid = op["new_id"]
        members = [self.body(t) for t in op["targets"]]
        selected = {obj.BodyId for obj in members}
        parent = self._group_parent(op["assembly"], selected) if op.get("assembly") else None
        nodes = []
        seen_nodes = set()
        for obj in members:
            home = self.assembly_of(obj)
            if home is parent:
                ref = self.board(obj)
                node = ref.row_host if ref.is_station else obj
            else:
                node = self._outermost(home, selected, parent)
                if node is None:
                    raise OpError(f"'{obj.BodyId}' is already in an assembly", about=[obj.BodyId])
            if node.Name not in seen_nodes:
                seen_nodes.add(node.Name)
                nodes.append(node)
        g = self._new_group(aid)
        g.Label = op.get("name", aid)
        for node in nodes:
            for other in list(node.InList):
                if other.TypeId == "App::DocumentObjectGroup":
                    other.removeObject(node)
            g.addObject(node)
        if members:
            def nearest_corner(obj):
                box = self.world_shape(obj).BoundBox
                return sum(min(x * x, y * y) for x, y in
                           ((box.XMin, box.XMax), (box.YMin, box.YMax), (box.ZMin, box.ZMax)))
            anchor = min(members, key=nearest_corner) if op.get("box") else members[0]
            self.place_assembly(g, anchor.BodyId)
            if parent is not None:
                self._nest_group(g, parent)
        return list(op["targets"])

    def _outermost(self, group, selected, parent=None):
        """The whole child of the open parent (or model) containing group, including a row that repeats it.
        Return None if any board of that child is missing from the selection."""
        while group is not parent:
            if group is None:
                return None
            node, boards = group, self.assembly_leaf_members(group)
            if is_array_assembly(group) and group.outer is None:
                node, boards = group.arr, self.draft_row_members(group.arr)
            if not all(m.BodyId in selected for m in boards):
                return None
            group = self.assembly_of(node)
        return node

    def op_ungroup(self, op):
        """T238: the target boards leave their assembly without moving; a row leaves whole (its holder stops following
        the assembly), an assembly left with one member or none goes, and a pulled piece that leaves starts at its
        corner nearest the model's origin (A48). A group named in `apart` comes apart one level: what is in it, a pair,
        a row or another group, comes out as it is (H878)."""
        self.doc.recompute()
        groups, inside = {}, set()
        for aid in op.get("apart", ()):
            g = self.assemblies().get(aid)
            if g is None:
                raise OpError(f"group '{aid}' no longer exists", about=[aid])
            if is_array_assembly(g):                 # a copy in a row comes apart by its boards, below
                continue
            if getattr(g, "SSKind", "") == "mirror":
                raise OpError(MIRROR_STAYS, about=[aid])
            groups[g.Name] = (g, self.assembly_members(g))
            inside |= {o.BodyId for o in self.assembly_leaf_members(g)}
        for bid in dict.fromkeys(op["targets"]):
            if bid in inside:
                continue
            obj = self.body(bid)
            g = self.assembly_of(obj)
            if g is None:
                raise OpError(f"'{bid}' isn't in an assembly", about=[bid])
            if getattr(g, "SSKind", "") == "mirror":
                raise OpError(MIRROR_STAYS, about=[bid])
            groups.setdefault(g.Name, (g, []))[1].append(obj)
        sources = self.row_sources()
        changed, kept, pieces, split = [], [], set(), {}
        for g, chosen in groups.values():
            if is_array_assembly(g):                 # a copy in a row: what leaves it leaves every copy
                split.setdefault((g.arr.Name, (g.inner or {}).get("body_name", "")), (g, set()))[1].update(
                    o._part["body_name"] for o in chosen)
                continue
            members = self.assembly_members(g)
            rows = {self.row_of(o, sources) for o in chosen} - {""}
            leaving = [o for o in members if o in chosen or self.row_of(o, sources) in rows]
            if len(members) - len(leaving) <= 1:
                leaving = members
            pose = self.assembly_pose(g)
            parent = self.assembly_of(g)
            pieces |= {o.BodyId for o in leaving
                       if getattr(o, "SSPulledFrom", "") or o.BodyId == getattr(g, "SSPulledPiece", "")}
            released_arrays = set()
            for obj in leaving:
                ref = self.board(obj)
                if ref.is_station:
                    target = ref.row_host
                    if target.Name not in released_arrays:
                        released_arrays.add(target.Name)
                        self.clear_motion(target, "Placement.Base", pose)
                        if target in g.Group:
                            g.removeObject(target)
                        if parent is not None and target not in parent.Group:
                            parent.addObject(target)
                    continue
                self.release_from_assembly(obj, pose)
                g.removeObject(obj)
                if parent is not None:
                    parent.addObject(obj)
                for link in obj.InList:
                    if getattr(link, "SSRole", "") == "mirror-placed-source":
                        self.bind_placed_mirror_link(link)
            if leaving == members:
                inner = [o for o in g.Group if getattr(o, "SSRole", "") == "assembly"] if g.AssemblyId in op.get("apart", ()) else []
                changed += [o.BodyId for sub in inner for o in self.assembly_leaf_members(sub)]
                for other in self.doc.Objects:      # nothing else may keep following the pose that goes
                    if other is not pose and self.follows_motion(other, pose):
                        path = self.board(other).motion_path
                        self.clear_motion(other, path, pose)
                for sub in inner:
                    g.removeObject(sub)
                    if parent is not None:
                        parent.addObject(sub)
                if parent is not None:
                    kept.append(parent)
                if pose is not None:
                    self.doc.removeObject(pose.Name)
                self.doc.removeObject(g.Name)
            else:
                kept.append(g)
            changed += [o.BodyId for o in leaving]
        for _, (g, leaving) in sorted(split.items(), key=lambda item: not item[0][1]):     # an inner group last
            changed += self.split_group_row(g.arr, g, leaving)
        self.doc.recompute()
        for g in kept:                              # a departed anchor hands the frame to a member that stays
            self.place_assembly(g)
            parent = self.assembly_of(g)
            if parent is not None:
                self._nest_group(g, parent)
        for bid in sorted(pieces):
            obj = self.body(bid)
            if getattr(obj, "SSPulledFrom", ""):
                obj.SSPulledFrom = ""
            self.rebase_at_corner(obj, V(0, 0, 0))
        return changed

    def repeated_groups(self, groups, targets):
        """Each group a row can repeat whole, as (its App::Part, its boards in `targets` order): the outermost of the
        op's `groups` that are picked whole."""
        homes = [g for aid in groups if (g := self.assemblies().get(aid)) is not None and not is_array_assembly(g)]
        for group in homes:
            if self.assembly_of(group) in homes:
                continue
            boards = {o.BodyId for o in self.assembly_leaf_members(group)}
            if boards and boards <= set(targets) and (part := self.repeatable(group)) is not None:
                yield part, [t for t in targets if t in boards]

    def repeatable(self, group):
        """`group` as the App::Part one array can repeat. A group made with Group or Mirror is a folder until then (it
        doesn't move its boards' frames); its boards go into a Part standing at its first board, each group in it into
        a Part inside that one, and nothing moves. None for a group that holds a row, or that something outside it
        reads: it is copied once per step instead (move.py)."""
        if is_component(group):
            return group
        folders, boards, own = [(group, None)], [], set()
        for folder, _ in folders:                   # grows as it goes: a group's own groups follow it
            pose = self.assembly_pose(folder)
            own |= {folder.Name, *([pose.Name] if pose is not None else ())}
            for o in folder.Group:
                if getattr(o, "SSRole", "") == "assembly":
                    folders.append((o, folder))
                elif getattr(o, "BodyId", "") in self._trims_lifted:
                    return None                       # each copy's joints follow that copy's own boards (trim.py)
                elif getattr(o, "SSRole", "") == "body" and self.row_slot(o) is None and not self.arrays_of(o):
                    boards.append((o, folder))
                    own |= {o.Name, *(f.Name for f in getattr(o, "Group", ()))}
                elif o.TypeId != "App::Origin":
                    return None
        sources, wrappers = {}, []
        for o, _ in boards:
            if self.board(o).is_mirror:
                wrappers += (steps := self._mirror_wrappers(o))
                sources[o.Name] = self._wrapped(steps[-1]) if steps else o.Source
        own |= {w.Name for w in wrappers}
        outside = [(m, o) for o, _ in boards for m in self.outside_readers(o, own)]
        own |= {o.Name for m, _ in outside for o in self._mirror_wrappers(m)} | {m.Name for m, _ in outside}
        if any(source.Name not in own for source in sources.values()) or not all(
                reader.Name in own for o in [*(o for o, _ in boards), *wrappers] for reader in o.InList):
            return None
        home = self.assembly_of(group)
        anchor = next((o for o, _ in boards if o.BodyId == getattr(group, "SSAnchor", "") and o.Name not in sources),
                      next(o for o, _ in boards if o.Name not in sources))
        base = V(self.board(anchor).world_placement.Base)
        world = {o.Name: mirror_plane_of(o) if o.Name in sources else self.board(o).world_placement for o, _ in boards}
        poses = [pose for folder, _ in folders if (pose := self.assembly_pose(folder)) is not None]
        for o in [*(o for o, _ in boards), *(f for f, _ in folders), *poses]:
            for path, expression in o.ExpressionEngine:
                if any(f"{pose.Name}." in expression for pose in poses):
                    o.setExpression(path, None)
        parts = {}
        for folder, outer in folders:
            part = parts[folder.Name] = self.doc.addObject("App::Part", "Component" if outer is None else "Group")
            add_props(part, SSRole="assembly", AssemblyId=folder.AssemblyId,
                      SSKind=getattr(folder, "SSKind", "") or "component")
            if outer is None:
                part.Placement = App.Placement(base, App.Rotation())
            else:
                parts[outer.Name].addObject(part)
        for o, folder in boards:
            folder.removeObject(o)
            parts[folder.Name].addObject(o)
            if o.Name in sources:
                point, normal = world[o.Name]
                o.Source, o.Base, o.Normal = sources[o.Name], point - base, normal
            else:
                o.Placement = App.Placement(-base, App.Rotation()).multiply(world[o.Name])
        labels, whole = {f.Name: f.Label for f, _ in folders}, parts[group.Name]
        if home is not None:
            home.removeObject(group)
            home.addObject(whole)
        for wrapper in wrappers:
            if self.doc.getObject(wrapper.Name) is not None:
                self.doc.removeObject(wrapper.Name)
        for o in [*reversed([f for f, _ in folders]), *poses]:
            self.doc.removeObject(o.Name)
        for name, part in parts.items():
            set_label(part, labels[name])
        for m, o in outside:
            self.reread(m, o)
        return whole

    @staticmethod
    def _wrapped(wrapper):
        return wrapper.Links[0] if wrapper.SSRole == "mirror-input" else wrapper.LinkedObject

    def _mirror_wrappers(self, mirror):
        """The hidden objects between a mirror, or a piece on a face, and the board it reads (mirror.py placed_source)."""
        steps = []
        source = mirror.Source if mirror.TypeId == "Part::Mirroring" else mirror.AttachmentSupport[0][0]
        while getattr(source, "SSRole", "") in ("mirror-input", "mirror-placed-source"):
            steps.append(source)
            source = self._wrapped(source)
        return steps

    def outside_readers(self, board, inside):
        """The mirrors of `board` and the pieces on its faces that aren't among `inside` (names), reading it straight or
        through hidden inputs."""
        found, queue = [], list(board.InList)
        for reader in queue:
            if reader.Name in inside:
                continue
            if reader.TypeId == "Part::Mirroring" or self.face_support(reader) is not None:
                found.append(reader)
            elif getattr(reader, "SSRole", "") in ("mirror-input", "mirror-placed-source"):
                queue += reader.InList
        return list(dict.fromkeys(found))

    def reread(self, reader, board):
        """Give a mirror, or a piece on a face, a new input reading `board` where it is now, and drop the old one."""
        old = self._mirror_wrappers(reader)
        owner = reader.getParentGeoFeatureGroup()
        if reader.TypeId == "Part::Mirroring":
            reader.Source = self.mirror_input(board, reader.Label, owner)
        else:
            reader.AttachmentSupport = [(self.placed_source(board, owner), reader.AttachmentSupport[0][1])]
        for wrapper in old:
            if not wrapper.InList:
                wrapper.setExpression("Placement", None)
                self.doc.removeObject(wrapper.Name)

    def split_group_row(self, arr, group, leaving):
        """The boards whose Bodies are named in `leaving` leave `group`, a group of a row's copy, in every copy; no board
        moves. Out of a group inside the repeated one, they join the group around it. Out of the repeated group itself,
        each becomes a row of its own at the same spacing. A group left with one board or none goes, and what was
        in it leaves too. Returns the boards that left."""
        copies = [entry["parts"][0]["id"] for entry in self.draft_entries(arr) if entry.get("external")]
        self.op_detach({"targets": [bid for bid in copies if bid in self.bodies()]})
        entries = self.draft_entries(arr)
        inner = group.inner["body_name"] if group.inner else ""
        direct = [p["body_name"] for p in entries[0]["parts"] if p.get("group", "") == inner]
        goes = len(direct) - len(leaving) <= 1
        leaving = direct if goes else [name for name in direct if name in leaving]
        moved = [p["id"] for e in entries for p in e["parts"] if p["body_name"] in leaving
                 and not (e.get("deleted") or p.get("deleted"))]
        if inner:
            self._leave_inner_group(arr, entries, inner, leaving, goes)
            return moved
        below = [g["body_name"] for g in entries[0].get("groups", ()) if not g.get("inside")] if goes else []
        rows = [self._part_row(arr, entries, name) for name in leaving] + [
            self._group_row(arr, entries, name) for name in below]
        part = arr.Base
        if goes:
            self._set_draft_entries(arr, [{**e, "parts": [], "groups": []} for e in entries])
        else:
            self._set_draft_entries(arr, [{**e, "parts": (kept := [p for p in e["parts"] if p["body_name"] not in leaving]),
                                           "id": kept[0]["id"]} for e in entries])
            arr.SSSource = self.draft_entries(arr)[0]["id"]
        for make in rows:                            # the ids are free from here
            make()
        if goes:
            arr.SSRole = part.SSRole = "deleted"
            self.remove_unneeded()
        return moved

    def _leave_inner_group(self, arr, entries, inner, leaving, goes):
        """Boards leave a group inside the repeated one for the group around it (split_group_row)."""
        part = self.doc.getObject(inner)
        outer = next(g.get("inside", "") for g in entries[0]["groups"] if g["body_name"] == inner)
        home = self.doc.getObject(outer) if outer else arr.Base
        for name in [*leaving, *([o.Name for o in part.Group if o.TypeId == "App::Part"] if goes else ())]:
            sub = self.doc.getObject(name)
            part.removeObject(sub)
            home.addObject(sub)
        for e in entries:
            for p in e["parts"]:
                if p["body_name"] in leaving:
                    p["group"] = outer
            if goes:
                e["groups"] = [{**g, "inside": outer} if g.get("inside") == inner else g
                               for g in e["groups"] if g["body_name"] != inner]
        self._set_draft_entries(arr, entries)
        if goes:
            self.doc.removeObject(inner)

    def _part_row(self, arr, entries, name):
        """One board of a repeated group as a row of its own, made when what's returned is called."""
        sub = self.doc.getObject(name)
        stations = [(e, next(p for p in e["parts"] if p["body_name"] == name)) for e in entries]

        def make():
            sub.SSRole, sub.BodyId, sub.Placement = "body", stations[0][1]["id"], arr.Placement.multiply(sub.Placement)
            ids = self._ids_of_split([(e, p) for e, p in stations])
            return self._make_draft_row(sub, arr.SSOp, ids[1:], *self._same_build(arr))[0]

        return self._split_row(arr, entries, [sub], make)

    def _group_row(self, arr, entries, name):
        """A group inside a repeated group as a row of its own, made when what's returned is called."""
        part = self.doc.getObject(name)
        inside = [part, *(g for g, _ in self.inner_groups(part))]
        names = {g.Name for g in inside}
        subs = [self.doc.getObject(p["body_name"]) for p in entries[0]["parts"] if p.get("group") in names]
        infos = {g["body_name"]: [next(h for h in e["groups"] if h["body_name"] == g["body_name"]) for e in entries]
                 for g in entries[0]["groups"] if g["body_name"] in names}

        def make():
            part.Placement = arr.Placement
            for g in inside:
                g.SSRole, g.AssemblyId = "assembly", infos[g.Name][0]["id"]
            ids = [self._ids_of_split([(e, next(p for p in e["parts"] if p["body_name"] == sub.Name)) for e in entries])
                   for sub in subs]
            for sub, own in zip(subs, ids):
                sub.SSRole, sub.BodyId = "body", own[0]
            groups = {made[0]["id"]: [h["id"] for h in made[1:]] for made in infos.values()}
            return self._make_component_row(part, [own[0] for own in ids], arr.SSOp, [bid for own in ids for bid in own[1:]],
                                            groups, *self._same_build(arr))[0]

        return self._split_row(arr, entries, [part], make)

    @staticmethod
    def _ids_of_split(stations):
        """One board's id in every copy; the slot of a deleted one takes an id of its own, as its id may live on."""
        return [f"{p['id']}_gone" if e.get("deleted") or p.get("deleted") else p["id"] for e, p in stations]

    def _split_row(self, arr, entries, taken, make):
        """What makes a row of `taken`, objects of the Part `arr` repeats, leaving every board where it is."""
        slots = [arr.Placement.multiply(self.draft_slot_local_placement(arr, k, e)) for k, e in enumerate(entries)]
        old = {p["id"]: p for e in entries for p in e["parts"]}
        lost = [bool(e.get("deleted")) for e in entries]

        def finish():
            for o in taken:
                o.getParentGeoFeatureGroup().removeObject(o)
                if getattr(o, "AttachmentSupport", None):
                    o.MapMode = "Deactivated"          # the face it was pulled off is in another row now
            row = make()
            own = self.draft_entries(row)
            for entry, gone in zip(own, lost):
                items = entry.get("parts") or [entry]
                for item in items:
                    was = old.get(item["id"])
                    item.update(label=was["label"], hidden=bool(was.get("hidden"))) if was else item.update(deleted=True)
                entry["deleted"] = gone or all(item.get("deleted") for item in items)
            self._set_draft_entries(row, own)
            if row_answers(arr).point_stations:
                row = self.convert_ortho_to_point(row)
            for k, entry in self.draft_active_slots(row):
                if entry.get("deleted"):
                    continue
                member = next(m for m in self.draft_row_members(row) if m._entry["id"] == entry["id"])
                at = int(entry.get("index", k))
                first = member.LinkedObject.Placement if member._part is not None else App.Placement()
                off = slots[at].Base - member.Placement.multiply(first.inverse()).Base
                if member._part is None:
                    off = slots[at].multiply(row_offset).Base - member.Placement.Base
                if off.Length > TOL:
                    row, _ = self.move_draft_station(member, off)
            if home is not None and self.assembly_of(row) is None:
                home.addObject(row)
                self.bind_row_to_assembly(row, home)

        home = self.assembly_of(arr)
        row_offset = taken[0].Placement
        return finish

    def release_from_assembly(self, obj, pose):
        """Stop `obj` (and its rows and hidden mirror inputs) following the assembly's position, where it is now."""
        if pose is None:
            return
        followers = [obj, *(a for a in self.arrays_of(obj) if a.SSSource == obj.BodyId)]
        src = obj
        while (sref := self.board(src)).is_mirror:
            src = sref.mirror_source
            if getattr(src, "SSRole", "") in ("source", "deleted"):
                followers.append(src)
        for o in followers:
            self.clear_motion(o, self.board(o).motion_path, pose)

    @staticmethod
    def _base_drawing(part):
        """The drawing a board's first extrusion or Pad pulled (through cuts, merges and fits), or None."""
        cur, seen = getattr(part, "Tip", None), set()
        while cur is not None and cur.Name not in seen:
            seen.add(cur.Name)
            if cur.TypeId == "PartDesign::Pad" and getattr(cur, "BaseFeature", None) is None:
                return cur.Profile[0] if getattr(cur, "Profile", None) else None
            if cur.TypeId in ("PartDesign::Pad", "PartDesign::Pocket") and getattr(cur, "BaseFeature", None) is not None:
                cur = cur.BaseFeature
                continue
            cur = getattr(cur, "SSStock", None) or getattr(cur, "Base", None)
        return None

    def rebase_at_corner(self, obj, origin):
        """A48: put a board's start at its drawing's corner nearest `origin`, without moving it in the world.
        A rectangle is redrawn from that corner (its sides turned so the normal stays, as `_rect_from_corner`), a
        face keeps its axes; circles and polygons keep their centre. A shared definition isn't re-based (its other
        instances or row would carry the change). Returns whether the board's start changed."""
        ref = self.board(obj)
        if ref.is_body:
            part, frame = obj, obj.Placement
        elif ref.is_instance and not self.linked_instances(obj) and not self.arrays_of(obj):
            part, frame = obj.LinkedObject, obj.Placement.multiply(obj.LinkedObject.Placement)
        else:
            return False
        drawing = self._base_drawing(part)
        dims = self._sketch_rect_dims(drawing) if drawing is not None else None
        if drawing is None or (drawing.TypeId != "Part::Feature" and dims is None) or drawing not in part.Group:
            return False
        if dims is not None:
            p0, rot = drawing.Placement.Base, drawing.Placement.Rotation
            d_len, d_wid = dims
            ex, ey = rot.multVec(V(d_len, 0, 0)), rot.multVec(V(0, d_wid, 0))
            starts = [(p0, ex, ey), (p0 + ex, ey, ex * -1), (p0 + ex + ey, ex * -1, ey * -1), (p0 + ey, ey * -1, ex)]
            corner = self.corner_nearest([frame.multVec(s[0]) for s in starts], origin)
            start, sx, sy = next(s for s in starts if (frame.multVec(s[0]) - corner).Length < 1e-6)
            delta = App.Placement(start, App.Rotation(unit(sx), unit(sy), unit(sx.cross(sy)), "ZXY"))
        else:
            face = drawing.Shape.Faces[0] if drawing.Shape.Faces else drawing.Shape
            wire = face.OuterWire.OrderedVertexes if hasattr(face, "OuterWire") else face.Vertexes
            corner = self.corner_nearest([frame.multVec(v.Point) for v in wire], origin)
            delta = App.Placement(frame.inverse().multVec(corner), App.Rotation())
        if delta.isIdentity(1e-9):
            return False
        inv = delta.inverse()
        for feat in part.Group:
            if feat.TypeId in _FIXED_TYPES:
                continue
            if feat is drawing and dims is not None:
                feat.Placement = App.Placement()
                feat.setDatum("Length", App.Units.Quantity(f"{sx.Length} mm"))
                feat.setDatum("Width", App.Units.Quantity(f"{sy.Length} mm"))
            elif feat.TypeId in _DERIVED_TYPES:
                feat.touch()
            elif feat.TypeId == "Part::Feature":
                if hasattr(feat, "SSFitCorners"):
                    feat.SSFitCorners = [inv.multVec(p) for p in feat.SSFitCorners]
                where = feat.Placement
                feat.Placement = App.Placement()
                shape = feat.Shape.copy()
                shape.transformShape(inv.multiply(where).toMatrix(), True)
                feat.Shape = shape
            elif hasattr(feat, "Placement"):
                feat.Placement = inv.multiply(feat.Placement)
        obj.Placement = obj.Placement.multiply(delta)
        self.doc.recompute()
        return True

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
        # If source (or any sibling) lives in a LinearPattern row, convert to Draft Ortho/Point Link Array
        # so multi-Body component rows stay a Draft Link Array (A54/A56).
        for cand in [source, *siblings]:
            cref = self.board(cand)
            if cref.is_linear_station:
                lp = cand.arr
                body = cref.row_host
                row_pl = body.Placement
                row_label = lp.Label
                u = self.linear_row_axis_local(lp)
                g_def = self.linear_row_default_gap(lp)
                local_step = u * g_def
                occ = int(lp.Occurrences)
                entries = self.draft_entries(lp)
                lp_op, lp_source = lp.SSOp, lp.SSSource
                outside = outside_dependents(lp)
                post_pattern = self.take_post_pattern_pushes(body, lp)
                self.repoint_through(outside, lp.Name, body)
                lp_dist, lp_span = bool(getattr(lp, "Distributed", False)), V(getattr(lp, "Span", V()))
                self._strip_linear_pattern(body, lp, lp_source)
                import Draft
                App.setActiveDocument(self.doc.Name)
                arr_o = Draft.make_ortho_array(body, v_x=local_step, v_y=V(0, 1, 0), v_z=V(0, 0, 1),
                                               n_x=occ, n_y=1, n_z=1, use_link=True)
                arr_o.Label = row_label
                arr_o.Placement = row_pl
                arr_o.AlwaysSyncPlacement = True
                arr_o.ExpandArray = False
                body.Visibility = False
                add_props(arr_o, SSRole="array", SSArrayKind="ortho", SSOp=lp_op, SSSource=lp_source,
                          Distributed=lp_dist, Span=lp_span, SSStep=local_step,
                          SSMembers=json.dumps(entries, separators=(",", ":")))
                if lp_dist and occ > 1:
                    for c in "xyz":
                        arr_o.setExpression(f"IntervalX.{c}", f"Span.{c} * 1 mm / (NumberX - 1)")
                self.restore_post_pattern_pushes(arr_o, post_pattern, outside)
                self.rebind_outside_row(outside, body, arr_o)
                source = self.body(source.BodyId)
                siblings = [self.body(s.BodyId) for s in siblings if s.BodyId in self.bodies()]
                break
        # If source (or any sibling) lives in a Draft Link Array, upgrade that array's Base to an App::Part
        # component holding both the board Body and the pulled piece Body (H314/H317 "B separate").
        draft_arrs = {}
        for cand in [source, *siblings]:
            if self.board(cand).is_station:
                draft_arrs[cand.arr.Name] = cand.arr
        if draft_arrs:
            dfn = source.LinkedObject
            first_arr = next(iter(draft_arrs.values()))
            already_comp = (getattr(first_arr.Base, "SSRole", "") == "component-definition"
                            and first_arr.Base.TypeId == "App::Part")
            if already_comp:
                comp = first_arr.Base
                piece.SSRole = "component-part"
                piece.Placement = dfn.Placement.multiply(relative)
                comp.addObject(piece)
                comp.Visibility = False
            else:
                comp = self.doc.addObject("App::Part", "Component")
                set_label(comp, name or group or f"{dfn.Label} component")
                add_props(comp, SSRole="component-definition", SSKind="component")
                for g in list(dfn.InList):
                    if g.TypeId == "App::DocumentObjectGroup":
                        g.removeObject(dfn)
                comp.addObject(dfn)
                dfn.SSRole = "component-part"
                dfn.Placement = App.Placement()
                piece.SSRole = "component-part"
                piece.Placement = relative
                comp.addObject(piece)
                comp.Visibility = False
            changed = []
            for arr in draft_arrs.values():
                if not already_comp:
                    arr.Base = comp
                comp.Visibility = False
                entries = self.draft_entries(arr)
                new_entries = []
                for e in entries:
                    ne = dict(e)
                    bid = ne["id"]
                    part = next((p for p in ne.get("parts", ()) if p["body_name"] == dfn.Name), None)
                    anchor = part["id"] if part is not None else bid
                    pid = piece.BodyId if anchor == source.BodyId else self.linked_pull_id("piece", piece.BodyId, bid)
                    if already_comp and "parts" in ne:
                        ne["parts"] = list(ne["parts"]) + [
                            {"id": pid, "body_name": piece.Name, "label": piece.Label,
                             "hidden": False, "pulled_from": anchor},
                        ]
                    else:
                        aid = (group or assembly_id) if anchor == source.BodyId else self.linked_pull_id("assembly", piece.BodyId, bid)
                        ne["assembly_id"] = aid
                        ne["assembly_label"] = name or aid
                        ne["parts"] = [
                            {"id": bid, "body_name": dfn.Name, "label": ne.get("label") or dfn.Label,
                             "hidden": bool(ne.get("hidden", False)), "pulled_from": ""},
                            {"id": pid, "body_name": piece.Name, "label": piece.Label,
                             "hidden": False, "pulled_from": bid},
                        ]
                    new_entries.append(ne)
                    if not ne.get("deleted") and not ne.get("external"):
                        changed.extend((bid, pid))
                self._set_draft_entries(arr, new_entries)
            # Any non-array standalone App::Link siblings still get their own linked piece.
            extra_siblings = [s for s in siblings if not self.board(s).is_station]
            if extra_siblings:
                for anchor in extra_siblings:
                    bid = self.linked_pull_id("piece", piece.BodyId, anchor.BodyId)
                    link = self.new_link(piece, bid, anchor.Placement.multiply(relative))
                    set_label(link, piece.Label)
                    add_props(link, SSPulledFrom=anchor.BodyId)
                    aid = self.linked_pull_id("assembly", piece.BodyId, anchor.BodyId)
                    assembly = self.assembly_of(anchor)
                    if assembly is None:
                        self.op_make_assembly({"targets": [anchor.BodyId, link.BodyId], "new_id": aid, "name": name or aid})
                    else:
                        assembly.addObject(link)
                        self.bind_assembly_member(link, assembly)
                    changed.extend((anchor.BodyId, link.BodyId))
            return list(dict.fromkeys(changed))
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
                link = self.new_link(repeated_by(primary), bid, anchor.Placement.multiply(relative))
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
            changed.extend((anchor.BodyId, link.BodyId))
        return changed

    def copy_into_assembly(self, bid, aid, made, home, source):
        """A copy of a board in a wholly copied assembly goes into that copy's new assembly (I47), not the old one."""
        g, anchor, copies = made.get(aid, (None, "", {}))
        if g is None:
            g = self._new_group(aid)
        obj = self.body(bid)
        original = self.assemblies()[home]
        copies[source] = obj
        made[aid] = (g, bid if getattr(original, "SSAnchor", "") == source else anchor, copies)
        old = self.assembly_pose(original)
        self.clear_motion(obj, self.board(obj).motion_path, old)
        for other in obj.InList:
            if other.TypeId == "App::DocumentObjectGroup" and getattr(other, "SSRole", "") == "assembly":
                other.removeObject(obj)
        g.addObject(obj)

    def finish_assembly_copies(self, groups, made):
        """Each new group of a copy, `groups` {copied group: its new ids, one per copy}, goes inside the copy of the group
        its original is in; a group's own groups are placed before it, as they follow it."""
        ids = {home: new if isinstance(new, list) else [new] for home, new in groups.items() if home in self.assemblies()}
        inside = {home: getattr(self.assembly_of(self.assemblies()[home]), "AssemblyId", "") for home in ids}
        for home in sorted(ids, key=lambda h: -self._group_depth(self.assemblies()[h])):
            for k, aid in enumerate(ids[home]):
                if aid not in made:
                    continue
                self.finish_assembly_copy(*made[aid])
                if inside[home] in ids:
                    outer = ids[inside[home]][k]
                    if outer not in made:                # a group of groups alone has no copied board to make it
                        made[outer] = (self._new_group(outer), "", {})
                    made[outer][0].addObject(made[aid][0])
                elif inside[home]:
                    self._nest_group(made[aid][0], self.assemblies()[inside[home]])

    def _group_depth(self, group):
        return 0 if group is None else 1 + self._group_depth(self.assembly_of(group))

    def _new_group(self, aid):
        if aid in self.assemblies():
            raise OpError(f"assembly '{aid}' already exists", about=[aid])
        g = self.doc.addObject("App::DocumentObjectGroup", "Assembly")
        g.Label = aid
        add_props(g, SSRole="assembly", AssemblyId=aid)
        return g

    def finish_assembly_copy(self, assembly, anchor, copies):
        original = self.assembly_of(self.body(next(iter(copies)))) if copies else None
        if getattr(original, "SSKind", "") == "component":
            add_props(assembly, SSKind="component")
            if piece := copies.get(getattr(original, "SSPulledPiece", "")):
                add_props(assembly, SSPulledPiece=piece.BodyId)
        for source, link in copies.items():
            parent = getattr(self.body(source), "SSPulledFrom", "")
            if parent in copies:
                add_props(link, SSPulledFrom=copies[parent].BodyId)
        self.place_assembly(assembly, anchor)

    def move_assembly(self, g, vecv):
        """Move everything in an assembly by vecv. Each real board moves once (a flipped board's hidden original
        moves by the reflected vector); each mirror's plane shifts by what keeps its image moving with the rest."""
        return self.move_members(list(self.assembly_leaf_members(g)), vecv)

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
                 and all(o.Name in names for o in self.assembly_leaf_members(groups[name]))
                 and not (self.assembly_of(groups[name]) is not None
                          and any(getattr(o, "Replaced", False) for o in self.assembly_members(groups[name])))}
        moving_poses = [poses[name] for name in whole]
        motion_holders = {arr.Name: arr for o in members for arr in self.arrays_of(o)}
        holders = [*moving_poses, *motion_holders.values()]
        holders += [pose for pose in poses.values() if pose is not None and
                    any(holder in pose.OutListRecursive for holder in holders)]

        def follows_moving_holder(obj):
            return any(self.follows_motion(obj, holder) for holder in holders if holder is not obj)

        for arr in motion_holders.values():
            target_arr = row_host(arr)
            if follows_moving_holder(target_arr):
                continue
            self.shift_group_member(target_arr, "Placement.Base", vecv, self.assembly_pose(self.assembly_of(target_arr)))

        # Array mirrors and mirrors whose whole assembly is moving already follow their holder.
        mirrors = [o for o in members if self.board(o).is_mirror and self.row_slot(o) is None
                   and not follows_moving_holder(o)]
        refl = lambda v, n: v - n * (2 * v.dot(n))
        moves = {o.Name: vecv for o in members}
        hidden = []
        def follow_source(o):
            oref = self.board(o)
            src = oref.mirror_source
            if src.Name not in moves:
                moves[src.Name] = refl(moves[o.Name], unit(oref.mirror_plane[1]))
                hidden.append(src)
                if self.board(src).is_mirror:
                    mirrors.append(src)
                    follow_source(src)
                elif self.row_slot(src) is not None:
                    self.detach_array_member(src)

        # A flip owns the motion of its hidden input. Other copies can still read
        # that input, so resolve the flip before computing their plane shifts.
        for o in mirrors[:]:
            if getattr(o, "Replaced", False):
                follow_source(o)
        if allow_external:
            for o in mirrors[:]:
                follow_source(o)
        for o in mirrors:
            oref = self.board(o)
            src = oref.mirror_source
            if src.Name not in moves and follows_moving_holder(src):
                moves[src.Name] = vecv
            if src.Name not in moves:
                raise OpError(f"'{o.BodyId}' mirrors a board outside its assembly: move them separately", about=[o.BodyId])
            n = unit(oref.mirror_plane[1])
            rest = moves[o.Name] - refl(moves[src.Name], n)
            along = rest.dot(n)
            if (rest - n * along).Length > 1e-6:
                raise OpError(f"'{o.BodyId}' can't move with the rest: its original moves another way", about=[o.BodyId])
            delta = oref.parent_placement.Rotation.inverted().multVec(n * (along / 2))
            self.shift_group_member(o, "Base", delta, self.assembly_pose(self.assembly_of(o)))
        for o in members + hidden:
            oref = self.board(o)
            if oref.is_station or oref.is_mirror or o in members and (self.row_slot(o) is not None or follows_moving_holder(o)):
                continue
            if self.move_attached_piece(o, App.Placement(moves[o.Name], App.Rotation()), moves):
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

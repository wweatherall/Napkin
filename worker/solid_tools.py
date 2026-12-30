"""Solid tools (I95). One native Boolean, with editable source features retained in its dependency tree."""
from contextlib import contextmanager

import FreeCAD as App
import Part

from board_kinds import in_mirrored_pair, is_outside_feature, mirror_chain, outside_base
from boolean_check import overlaps
from common import OpError, V, add_props
from naming import set_label
from outside import IN_PLACE, is_outside_edit

CONTRACT = {
    "type": "solid",
    "fields": {
        "kind": {"kind": "string", "choices": ["union", "subtract", "intersect", "trim"]},
        "targets": {"kind": "[string]"},
        "inside": {"kind": "bool", "required": False, "default": False},
        # H699, I125: a Trim's cut follows its cutter (the default, as before); false keeps the cutter's shape as it is
        "follow": {"kind": "bool", "required": False, "default": True},
        # H784: how many of a Trim's first boards cut the rest. Without it, the Trim is made as it was before (trim.py)
        "cutters": {"kind": "integer", "required": False},
    },
    "refers_to": ["targets"],
    "creates": ["id"],
    "tool": "viewport/menus.gd",
}


def _valid_solid(shape):
    return not shape.isNull() and shape.isValid() and bool(shape.Solids) and shape.Volume > 1e-6


def _same_parent(objects):
    parents = [obj.getParentGeoFeatureGroup() for obj in objects]
    return all(parent == parents[0] for parent in parents)


class SolidActions:
    def _solid_scope(self, board, kind):
        """Where a Boolean from outside goes: on the one copy, or side of a mirrored pair, that was picked. A Trim made
        before H784 (the only kind that comes here now) changes both sides of a pair, as the files that have one expect."""
        scope = self.outside_scope(board)
        both = kind == "trim" and scope is not None and scope == board and not self.board(board).is_link
        return None if both else scope

    def op_solid(self, op):
        ids = op["targets"]
        if len(ids) < 2 or len(set(ids)) != len(ids):
            raise OpError("select at least two different boards for Solid Tools", about=ids)
        kind = op["kind"]
        follow = op.get("follow", True)
        cutters = op.get("cutters")
        if kind == "trim" and cutters is not None:
            done = self.trim_boards(op)
            if not follow:
                self.keep_trims_of(op["id"])
            return done
        boards = [self.body(bid) for bid in ids]
        if kind == "trim" and not follow:
            # trim_follows_cutter off: the cut keeps the cutter's shape as it is now, a plain solid (I125)
            import plane_fit
            done = self.op_solid(dict(op, follow=True))
            self.doc.recompute()
            for cut in self.doc.findObjects(Type="Part::Cut"):
                if getattr(cut, "SSOp", "") == op["id"] and cut.Tool is not None:
                    plane_fit.keep_cutter(self, cut)
            return done
        if kind == "trim" and op.get("follow") is True and not op.get("_framed"):
            # H699: the cutter read in the trimmed board's own frame (`plane_fit.refresh_trim_cutters`), so a cut
            # follows its cutter when either moves. Only a Trim that says so (sent since H699): older ones as before.
            import plane_fit
            done = self.op_solid(dict(op, _framed=True))
            cuts = [c for c in self.doc.findObjects(Type="Part::Cut")
                    if getattr(c, "SSOp", "") == op["id"] and c.Tool is not None and c.Tool.TypeId == "PartDesign::Body"]
            if cuts:
                self.doc.recompute()
                for cut in cuts:
                    plane_fit.frame_trim_cutter(self, cut)
            return done
        if kind == "trim" and not op.get("inside") and (cutters := self._solid_cutter_row(boards)) > 1 and len(boards) > cutters:
            # I122 / H716: a row picked as the cutter makes one Part::Cut per target with a compound of every
            # overlapping member, avoiding chained Cut + CompoundFilter recomputes.
            return self._solid_trim_row(op, boards, cutters)
        shapes = [self.world_shape(board) for board in boards]
        if not all(_valid_solid(shape) for shape in shapes):
            raise OpError("Solid Tools needs boards with valid solids", about=ids)
        cut = kind in ("subtract", "trim")
        if cut and not any(self._solid_overlap(shapes[0], other) for other in shapes[1:]):
            names = boards[1].Label if len(boards) == 2 else "any of the other boards"
            why = f"{boards[0].Label} doesn't overlap {names}, so there is nothing to cut"
            if not self.trim_may_miss:
                raise OpError(why, about=ids)
            self.trim_met = (ids, set(), why)
            return []
        if cut and self.trim_may_miss:
            met = {ids[0]} | {tid for tid, sh in zip(ids[1:], shapes[1:]) if self._solid_overlap(shapes[0], sh)}
            self.trim_met = (ids, met, "")
        if kind == "union" and self._solid_disjoint(shapes):
            return self._solid_component(op, boards)
        if not cut and not op.get("inside"):
            boards = self._solid_leave_copies(boards)
        cutter, receivers = (boards[0], boards[1:]) if cut else (None, boards[:1])

        refs = [self.board(board) for board in boards]
        if op.get("inside"):
            if any(ref.is_station for ref in refs):
                return self._solid_in_row(op, boards, cut)
            if all(ref.is_link for ref in refs):
                return self._solid_in_links(op, boards, cut)

        outside = not op.get("inside") and any(self._solid_scope(ref.obj, kind) is not None for ref in refs)
        tools = [cutter] if cut else boards[1:]
        # A tool attached to or built from the receiver (e.g. a piece pulled off its face, H506) would form a
        # dependency cycle if PartDesign::Boolean ran inside the receiver; `_solid_part` keeps the DAG acyclic (H930).
        if not outside and kind != "trim" and len(receivers) == 1 and all(
                ref.is_body and ref.obj.getParentGeoFeatureGroup() is None for ref in refs) and not any(
                receivers[0] is t or receivers[0] in t.OutListRecursive for t in tools):
            self._solid_pd(op, receivers[0], tools)
        else:
            self._solid_part(op, boards, cut, outside)
        return ids

    def _solid_leave_copies(self, boards):
        """A board joined to others from outside is no longer like its copies: it is made unique first, so the result is
        a step in a board of its own and stays put when what it was copied from, or its row, moves."""
        ids = [board.BodyId for board in boards]
        leaving = [bid for bid, board in zip(ids, boards) if not self.board(board).is_body or in_mirrored_pair(board)]
        if leaving:
            with self.row_trims_kept({"type": "make_unique"}):
                self.op_make_unique({"targets": leaving})
            self.doc.recompute()
        return [self.body(bid) for bid in ids]

    @staticmethod
    def _solid_overlap(a, b):
        """Asked of FreeCAD, then of points on both: its boolean can find nothing where there is plenty (H871)."""
        return bool(a.BoundBox.intersect(b.BoundBox)) and (a.common(b).Volume > 1e-6 or overlaps(a, b))

    def _solid_cutter_row(self, boards):
        """How many leading boards are copies of one row (1 when the first isn't in a row)."""
        if not self.board(boards[0]).is_station:
            return 1
        count = 1
        for board in boards[1:]:
            if not (self.board(board).is_station and board.arr == boards[0].arr):
                break
            count += 1
        return count

    def _solid_component(self, op, boards):
        """A disjoint Union groups the inputs, including any complete assemblies or rows."""
        ids = op["targets"]
        selected = set(ids)
        nodes = {}
        for board in boards:
            node = board
            if self.board(board).is_station:
                row = board.arr
                if all(member.BodyId in selected for member in self.draft_row_members(row)):
                    node = self._outside_frame(row)
            if not self.board(node).is_station and not op.get("inside"):
                while (home := self.assembly_of(node)) is not None and all(
                        member.BodyId in selected for member in self.assembly_leaf_members(home)):
                    node = home
            nodes[node.Name] = node
        nodes = list(nodes.values())
        if any(self.board(node).is_station for node in nodes) or not _same_parent(nodes):
            return self.op_make_assembly({"targets": ids, "new_id": op["id"], "name": "Component"})

        owner = nodes[0].getParentGeoFeatureGroup()
        component = self.doc.addObject("App::Part", "Component")
        if owner is not None:
            owner.addObject(component)
        set_label(component, "Component")
        add_props(component, SSRole="assembly", SSKind="component", AssemblyId=op["id"])
        for node in nodes:
            home = self.assembly_of(node)
            if home is not None and home.TypeId == "App::DocumentObjectGroup":
                self.clear_motion(node, self.board(node).motion_path, self.assembly_pose(home))
                home.removeObject(node)
            component.addObject(node)
        self.place_assembly(component, ids[0])
        return ids

    @staticmethod
    def _solid_disjoint(shapes):
        # Only group truly separate boards. Touching at an edge or point can produce
        # multiple solids too, but such a Union is a refusal under the solid policy.
        reached = {0}
        frontier = [0]
        while frontier:
            i = frontier.pop()
            for j, shape in enumerate(shapes):
                if j in reached:
                    continue
                if shapes[i].BoundBox.intersect(shape.BoundBox) and shapes[i].distToShape(shape)[0] < 1e-7:
                    reached.add(j)
                    frontier.append(j)
        return len(reached) != len(shapes)

    def _solid_pd(self, op, body, tools):
        links = []
        # PartDesign Boolean evaluates its tools in the destination Body's local
        # frame. Refer to each tool's live placement, relative to the frame at
        # the time of the operation. Moving the resulting Body then moves its Tip.
        for tool in tools:
            link = self.doc.addObject("App::Link", "BooleanTool")
            link.LinkedObject = tool
            add_props(link, SSRole="solid-support")
            link.addProperty("App::PropertyPlacement", "SSFrame", "Napkin")
            link.SSFrame = body.Placement.inverse()
            link.setExpression("Placement", f"SSFrame * {tool.Name}.Placement")
            link.Visibility = False
            links.append(link)
        grain = self.grain_local(body)
        old_tip = body.Tip
        result = body.newObject("PartDesign::Boolean", "SolidBoolean")
        result.setObjects(links)
        result.Type = {"union": 0, "subtract": 1, "intersect": 2}[op["kind"]]
        result.Refine = True
        set_label(result, op["kind"].title())
        add_props(result, SSOp=op["id"])
        body.Tip = result
        self.doc.recompute()
        self._solid_check(op, result)
        body.Tip = old_tip
        self.set_tip(body, result)
        body.SSGrain = grain
        for tool in tools:
            self._solid_consume(tool)

    def _solid_native(self, op, inputs, owner, *, tool=None):
        kind = op["kind"]
        if kind in ("subtract", "trim"):
            base = self._solid_compound(inputs[1:], owner)
            result = self.doc.addObject("Part::Cut", "SolidCut")
            if owner is not None:
                owner.addObject(result)
            result.Base, result.Tool = base, tool if tool is not None else inputs[0]
            base.Visibility = False
        else:
            typ = "Part::MultiFuse" if kind == "union" else "Part::MultiCommon"
            result = self.doc.addObject(typ, "SolidBoolean")
            if owner is not None:
                owner.addObject(result)
            result.Shapes = inputs
        result.Refine = True
        set_label(result, kind.title())
        add_props(result, SSOp=op["id"], SSRole="solid-support")
        result.Visibility = False
        return result

    def _solid_compound(self, inputs, owner, *, force=False):
        if len(inputs) == 1 and not force:
            return inputs[0]
        result = self.doc.addObject("Part::Compound", "CutTargets")
        if owner is not None:
            owner.addObject(result)
        set_label(result, "Boards to cut")
        add_props(result, SSRole="solid-support")
        result.Links = inputs
        return result

    def _solid_check(self, op, result, *, single=True, receiver=0):
        kind = op["kind"]
        if not self.settle_boolean(result):               # it may lean a ball out of the way and make the result again
            self.refuse_wrong(kind, op["targets"])
        shape = result.Shape
        if kind == "intersect" and (shape.isNull() or not shape.Solids):
            raise OpError("the selected boards have no solid overlap", about=op["targets"])
        if not result.isValid() or not _valid_solid(shape) or (single and len(shape.Solids) != 1):
            if kind in ("subtract", "trim"):
                bid = op["targets"][1 + receiver]
                label = self.body(bid).Label
                if _valid_solid(shape) and len(shape.Solids) > 1:
                    raise OpError(f"{kind.title()} would split {label} in two", about=[bid])
                raise OpError(f"{kind.title()} would not leave a valid solid in {label}", about=[bid])
            raise OpError(f"{kind.title()} would not leave a valid solid", about=op["targets"])

    def _solid_consume(self, obj):
        if self.board(obj).is_station:
            self._update_draft_member_field(obj.arr, obj.BodyId, "solid_consumed", True)
        else:
            obj.SSRole = "deleted"
            obj.Visibility = False

    def _solid_native_link(self, obj, owner):
        """Use a placed native link when a source is in a different coordinate system."""
        if obj.TypeId != "App::Part" and obj.getParentGeoFeatureGroup() == owner:
            return obj
        link = self.doc.addObject("App::Link", "SolidInput")
        if owner is not None:
            owner.addObject(link)
        link.LinkedObject = obj
        self.bind_placed_mirror_link(link)
        add_props(link, SSRole="solid-support")
        link.Visibility = False
        return link

    def _solid_station(self, member, owner):
        """Reference the board in its row's evaluated frame, with no indexed subelements."""
        mref = self.board(member)
        row = member.arr
        host = mref.outside_frame
        native = mref.native_source_object
        stencil = self.doc.addObject("App::Link", "StationStock")
        home = host.getParentGeoFeatureGroup()
        if home is not None:
            home.addObject(stencil)
        stencil.LinkedObject = native
        if mref.is_pattern_station:
            # A pattern station's native_source_object is its Pad/feature inside the host Body, which may carry
            # its own local Placement (e.g. Pad007 at (0, 127, 0) in the door's rail row).
            stencil.LinkTransform = True
        stencil.Placement = member.Placement
        local = self.draft_slot_local_placement(row, member.slot_idx, member._entry)
        offset = member.Placement.Base - host.Placement.multiply(local).Base
        self.follow_row_slot(stencil, row, member.SSArrayIndex, member._entry.get("station", ""),
                                         extra_offset=offset, nudge=member.SSArrayNudge)
        add_props(stencil, SSRole="solid-support", SSStationBody=member.BodyId, SSStationRow=row.Name)
        stencil.Visibility = False
        stencil = self._solid_native_link(stencil, owner)
        tip = mref.outside_tip
        return self._solid_edited_copy(member, tip, stencil, owner) if tip is not None else stencil

    def _solid_edited_copy(self, member, tip, stock, owner):
        """One copy as its row's edits left it: its own stock, the row's cuts made on it with the same tools, and what
        was pulled onto it. Not picked out of the edited row: the next board may stand right against this one, and a
        copy that is trimmed leaves its row, so the row no longer has it (T564)."""
        def made(kind, name, label, **props):
            obj = self.doc.addObject(kind, name)
            if owner is not None:
                owner.addObject(obj)
            for prop, value in props.items():
                setattr(obj, prop, value)
            set_label(obj, label)
            add_props(obj, SSRole="solid-support")
            obj.Visibility = False
            return obj

        def cut(piece, tools):
            if not tools:
                return piece
            tool = self._solid_compound(tools, owner)
            tool.Visibility = False
            return made("Part::Cut", "CutPiece", "Board with its row's cuts", Base=piece, Tool=tool, Refine=True)

        steps, step = [], tip
        while step is not None and is_outside_feature(step):
            steps.append(step)
            step = outside_base(step)
        shape, piece, tools = self.world_shape(member), stock, []
        for step in reversed(steps):
            if step.TypeId == "Part::Cut":
                tools.append(self._solid_native_link(step.Tool, owner))
            elif step.TypeId == "Part::Fuse" and self._solid_overlap(self._native_world_shape(step.Tool), shape):
                piece, tools = made("Part::MultiFuse", "PulledPiece", "Board and what was pulled onto it", Refine=True, Shapes=[
                    cut(piece, tools), self._solid_native_link(step.Tool, owner)]), []
        piece = cut(piece, tools)
        add_props(piece, SSRowTip=tip.Name)                # which edits it has: `_trim_source` makes it again after more
        return piece

    def _snapshot_station_cutters(self, row):
        """Record every StationStock stencil following `row` before a member leaves it (make_unique / detach)."""
        if row is None:
            return []
        from board_kinds import row_host
        host = row_host(row)
        host_names = {row.Name, host.Name}
        members = list(self.draft_row_members(row))
        saved = []
        for obj in self.doc.findObjects(Type="App::Link"):
            if not obj.Name.startswith("StationStock") or any(getattr(o, "SSTrimBy", "") for o in obj.InListRecursive):
                continue                                  # a trim's own link finds its cutter again (`refresh_trims`)
            st_row = getattr(obj, "SSStationRow", "")
            if st_row:
                if st_row != row.Name:
                    continue
                bid = getattr(obj, "SSStationBody", "")
            else:
                if not any(expr.startswith(f"{name}.") for name in host_names for _, expr in obj.ExpressionEngine):
                    continue
                if obj.Shape.isNull() or not members:
                    continue
                center = obj.Shape.BoundBox.Center
                match = min(members, key=lambda m: (self.world_shape(m).BoundBox.Center - center).Length)
                bid = match.BodyId
            if bid:
                saved.append((obj, bid))
        return saved

    def _rebind_station_cutters(self, saved, leaving_ids):
        """Keep every Trim cut made from a row station anchored to its original spot (or now-unique board)."""
        if not saved:
            return
        import plane_fit
        bodies = self.bodies()
        leaving = set(leaving_ids)
        for stencil, bid in saved:
            if self.doc.getObject(stencil.Name) is None:
                continue
            board = bodies.get(bid)
            if board is None:
                continue
            if bid in leaving or not self.board(board).is_station:
                # The cutter left the row: drop its stale row-slot expressions and re-point every Part::Cut using this
                # stencil (directly or via CutPiece) to the now-unique board so the cut stays where it was and follows
                # it with H699's switch on.
                for path, _ in list(stencil.ExpressionEngine):
                    if path.startswith(".Placement") or path.startswith("Placement"):
                        stencil.setExpression(path, None)
                cuts = []
                pending = [stencil]
                seen = set()
                while pending:
                    cur = pending.pop(0)
                    if cur is None or cur.Name in seen:
                        continue
                    seen.add(cur.Name)
                    for parent in cur.InList:
                        if parent.TypeId == "Part::Cut" and parent.Tool == cur:
                            cuts.append(parent)
                        elif getattr(parent, "SSRole", "") == "solid-support" and parent.TypeId in (
                                "Part::FeaturePython", "App::Link", "Part::Compound", "Part::Cut", "Part::MultiFuse"):
                            pending.append(parent)
                for cut in cuts:
                    if cut.Tool is not None and getattr(cut.Tool, "SSRole", "") == "cutter-kept":
                        continue
                    if cut.Tool is not None and getattr(cut.Tool, "SSTrimCutter", False):
                        cut.Tool.LinkedObject = board
                        continue
                    if cut.Tool is not None and cut.Tool.TypeId == "Part::Compound":
                        # Batched row Trim (H716): rebind only this leaving stencil so the other cutters stay intact.
                        stencil.LinkedObject = board
                        stencil.LinkTransform = True
                        stencil.Placement = App.Placement()
                        continue
                    cut.Tool = board
                    plane_fit.frame_trim_cutter(self, cut)
                continue
            # The cutter is still a station in its row (possibly with a new index or converted row host).
            for path, _ in list(stencil.ExpressionEngine):
                if path.startswith(".Placement") or path.startswith("Placement"):
                    stencil.setExpression(path, None)
            mref = self.board(board)
            new_row = board.arr
            new_host = mref.outside_frame
            local = self.draft_slot_local_placement(new_row, board.slot_idx, board._entry)
            offset = board.Placement.Base - new_host.Placement.multiply(local).Base
            stencil.Placement = board.Placement
            stencil.LinkTransform = bool(mref.is_pattern_station)
            self.follow_row_slot(stencil, new_row, board.SSArrayIndex, board._entry.get("station", ""),
                                 extra_offset=offset, nudge=board.SSArrayNudge)
            if hasattr(stencil, "SSStationRow"):
                stencil.SSStationRow = new_row.Name

    def _solid_filter(self, source, stencil, owner):
        """FreeCAD's Compound Filter selects by geometric contact with the source stock."""
        from CompoundTools.CompoundFilter import makeCompoundFilter

        result = makeCompoundFilter("CutPiece", owner if owner is not None else self.doc)
        result.Base, result.Stencil = source, stencil
        result.FilterType = "collision-pass"
        set_label(result, "Piece of Boolean")
        add_props(result, SSRole="solid-support")
        result.Visibility = False
        return result

    def _solid_placed_link(self, source, owner, offset, *, follow=False):
        """Read the source shape in the Boolean's coordinate system."""
        link = self.doc.addObject("App::Link", "SolidOperand")
        if owner is not None:
            owner.addObject(link)
        link.LinkedObject = source
        if follow:
            link.addProperty("App::PropertyPlacement", "SSOffset", "Napkin")
            link.SSOffset = offset
            link.setExpression("Placement", f"SSOffset * {source.Name}.Placement")
        else:
            link.Placement = offset
        add_props(link, SSRole="solid-support")
        link.Visibility = False
        return link

    def _solid_shifted_link(self, source, owner, offset):
        return self._solid_placed_link(source, owner, App.Placement(V(offset, 0, 0), App.Rotation()), follow=True)

    def _solid_trim_row(self, op, boards, cutters):
        """Cut each target once with a compound of every row member that overlaps it (I122, H716)."""
        ids = op["targets"]
        row_cutters, target_ids = ids[:cutters], ids[cutters:]
        target_boards = boards[cutters:]
        cutter_boards = {cid: boards[i] for i, cid in enumerate(row_cutters)}
        cutter_shapes = [(cid, self.world_shape(cutter_boards[cid])) for cid in row_cutters]
        if not all(_valid_solid(sh) for _, sh in cutter_shapes):
            raise OpError("Solid Tools needs boards with valid solids", about=ids)
        target_shapes = {tid: self.world_shape(tb) for tid, tb in zip(target_ids, target_boards)}
        if not all(_valid_solid(sh) for sh in target_shapes.values()):
            raise OpError("Solid Tools needs boards with valid solids", about=ids)

        hits_by_target = []
        for tid in target_ids:
            tshape = target_shapes[tid]
            hits = [cid for cid, cshape in cutter_shapes if self._solid_overlap(cshape, tshape)]
            if hits:
                hits_by_target.append((tid, hits))
        if not hits_by_target:
            names = target_boards[0].Label if len(target_ids) == 1 else "any of the selected targets"
            raise OpError(f"Nothing in {boards[0].Label}'s row overlaps {names}, so there is nothing to cut", about=ids)

        cutter_scope = self._solid_scope(boards[0], "trim")
        scope_groups = {}
        individual = []
        for tid, hits in hits_by_target:
            tb = self.body(tid)
            scope = self._solid_scope(tb, "trim")
            if scope is not None and scope != cutter_scope:
                scope_groups.setdefault(scope.Name, (scope, [], set()))
                scope_groups[scope.Name][1].append(tid)
                scope_groups[scope.Name][2].update(hits)
            else:
                individual.append((tid, hits))

        # Check whole_scope for each grouped outside scope (same rule as _solid_part).
        whole_scopes = []
        all_bodies = self.bodies()
        for scope, tids, hit_set in scope_groups.values():
            selected = set(tids)
            hit_shapes = [sh for cid, sh in cutter_shapes if cid in hit_set]
            is_whole = True
            for other in all_bodies.values():
                if other.BodyId in selected or self._solid_scope(other, "trim") != scope:
                    continue
                oshape = self.world_shape(other)
                if any(self._solid_overlap(oshape, csh) for csh in hit_shapes):
                    is_whole = False
                    break
            if is_whole:
                ordered_hits = [cid for cid in row_cutters if cid in hit_set]
                whole_scopes.append((scope, tids, ordered_hits))
            else:
                for tid in tids:
                    individual.append((tid, [cid for cid in row_cutters if cid in hit_set
                                             and any(t == tid and cid in hs for t, hs in hits_by_target)]))

        stencils = {}

        def stencil_for(cid, owner):
            key = (cid, owner.Name if owner is not None else "")
            if key not in stencils:
                stencils[key] = self._solid_station(cutter_boards[cid], owner)
            return stencils[key]

        # Whole-scope targets: one Part::Cut per scope with a compound of all hitting cutters.
        for scope, tids, hit_ids in whole_scopes:
            frame = self._outside_frame(scope)
            owner = frame.getParentGeoFeatureGroup()
            base = self._outside_input(scope, frame)
            tools = [stencil_for(cid, owner) for cid in hit_ids]
            self.doc.recompute()
            placed = []
            for tool in tools:
                placed.append(self._solid_outside_tool(tool, frame, owner))
            compound = self._solid_compound(placed, owner)
            compound.Visibility = False
            result = self._solid_native(op, [compound, base], owner, tool=compound)
            result.SSRole = "outside-feature"
            self._tag_outside_scope(result, scope)
            self.doc.recompute()
            self._solid_check(op, result, single=False)
            for tid in tids:
                tb = self.body(tid)
                pieces = len(self.world_shape(tb).Solids)
                if pieces != 1:
                    what = f"split {tb.Label} in two" if pieces > 1 else f"not leave a valid solid for {tb.Label}"
                    raise OpError(f"{op['kind'].title()} would {what}", about=[tid])
            result.Visibility = True

        # Individual targets: convert any partially consumed LinearPattern rows first, then one Part::Cut per target.
        if individual:
            removed = {tid for tid, _ in individual}
            rows = {self.body(tid).arr for tid in removed if self.board(self.body(tid)).is_linear_station}
            for row in rows:
                if any(m.BodyId not in removed for m in self.draft_row_members(row)):
                    self.convert_linear_to_point(row)
            # Converting a row replaces its members' objects: read the cutters and their stencils again (H791).
            cutter_boards = {cid: self.body(cid) for cid in row_cutters}
            stencils.clear()
            pending = []
            for tid, hit_ids in individual:
                tb = self.body(tid)
                owner = None
                base = (self._solid_station(tb, owner) if self.board(tb).is_station
                        else self._solid_native_link(tb, owner))
                tools = [stencil_for(cid, owner) for cid in hit_ids]
                compound = self._solid_compound(tools, owner)
                compound.Visibility = False
                cut = self._solid_native(op, [compound, base], owner, tool=compound)
                pending.append((tid, tb, owner, hit_ids[0], compound, cut))
            self.doc.recompute()
            consumed = []
            outside = any(self._solid_scope(b, "trim") is not None for b in boards)
            for tid, tb, owner, first_cid, compound, cut in pending:
                self._solid_check(dict(op, targets=[first_cid, tid]), cut)
                result = self._solid_output_body(cut, tb, owner)
                home = self.assembly_of(tb)
                if home is not None and home.TypeId == "App::DocumentObjectGroup" and not outside:
                    home.addObject(result)
                    self.bind_assembly_member(result, home)
                self._solid_mirrors_follow(tb, result, compound, kind=op["kind"])
                consumed.append(tb)
            for tb in consumed:
                self._solid_consume(tb)
            self._solid_promote_rows(consumed)
        return ids

    def _solid_part_results(self, op, inputs, owner):
        cut = op["kind"] in ("subtract", "trim")
        if not cut or len(inputs) == 2:
            result = self._solid_native(op, inputs, owner)
            self.doc.recompute()
            self._solid_check(op, result)
            return [result]

        # OCC fuses overlapping receivers placed in a single compound. Place
        # each cutter/stock pair in a separate region for the batched Cut, then
        # use native filters and links to return the results to their positions.
        self.doc.recompute()
        shapes = [self.world_shape(obj) for obj in inputs]
        lo = min(s.BoundBox.XMin for s in shapes)
        hi = max(s.BoundBox.XMax for s in shapes)
        pitch = max(2 * (hi - lo), 1)
        offsets = [pitch * i for i in range(len(inputs) - 1)]
        stocks = [self._solid_shifted_link(obj, owner, offset) for obj, offset in zip(inputs[1:], offsets)]
        tools = [self._solid_shifted_link(inputs[0], owner, offset) for offset in offsets]
        tool = self._solid_compound(tools, owner)
        tool.Visibility = False
        result = self._solid_native(op, [inputs[0], *stocks], owner, tool=tool)
        self.doc.recompute()
        self._solid_check(op, result, single=False)
        if len(result.Shape.Solids) != len(stocks):
            # Which board? Each pair sits in its own region along X, `pitch` apart.
            counts = [0] * len(stocks)
            for solid in result.Shape.Solids:
                counts[min(max(round((solid.CenterOfMass.x - lo) / pitch), 0), len(stocks) - 1)] += 1
            for i, count in enumerate(counts):
                if count != 1:
                    bid = op["targets"][1 + i]
                    label = self.body(bid).Label
                    what = f"split {label} in two" if count > 1 else f"cut {label} away entirely"
                    raise OpError(f"{op['kind'].title()} would {what}", about=[bid])
            raise OpError(f"{op['kind'].title()} would not leave one valid solid per board", about=op["targets"])
        outputs = []
        for stock, offset in zip(stocks, offsets):
            piece = self._solid_filter(result, stock, owner)
            link = self._solid_shifted_link(piece, owner, -offset)
            output = self._solid_compound([link], owner, force=True)
            output.Visibility = False
            outputs.append(output)
        self.doc.recompute()
        for i, output in enumerate(outputs):
            self._solid_check(op, output, receiver=i)
        return outputs

    def _solid_output_body(self, upstream, original, owner, *, component_part=False):
        bid = original.BodyId
        material = self.definition(original)
        grain = self.grain_world(original)
        c = self.doc.addObject("PartDesign::Body", "SolidBoard")
        if owner is not None:
            owner.addObject(c)
        c.AllowCompound = False
        c.BaseFeature = upstream
        set_label(c, original.Label)
        source_parent = self.board(original).parent_placement
        grain = self._parent_placement(c).Rotation.inverted().multVec(source_parent.Rotation.multVec(grain))
        add_props(c, BodyId=bid, SSRole="component-part" if component_part else "body",
                  SSMaterial=material.SSMaterial, SSGrain=grain,
                  ComponentName=getattr(material, "ComponentName", ""),
                  SSHidden=bool(getattr(original, "SSHidden", False)))
        if c.SSMaterial and hasattr(material, "ShapeMaterial"):
            c.ShapeMaterial = material.ShapeMaterial
            c.Tip.ShapeMaterial = material.ShapeMaterial
        upstream.Visibility = False
        return c

    def _solid_whole_scopes(self, op, boards):
        """The receivers of a cut from outside by the copy, row, component or side of a pair each is, [(scope, boards)],
        when one cut on top of each does it: None when one also holds the cutter or a board in its way not picked."""
        scope_of = lambda board: self._solid_scope(board, op["kind"])
        scopes = {}
        for board in boards[1:]:
            if (scope := scope_of(board)) is None:
                return None
            scopes.setdefault(scope.Name, (scope, []))[1].append(board)
        home = scope_of(boards[0])
        if home is not None and home.Name in scopes:
            return None
        picked, tool = {board.BodyId for board in boards[1:]}, self.world_shape(boards[0])
        for board in self.bodies().values():
            scope = None if board.BodyId in picked else scope_of(board)
            if scope is not None and scope.Name in scopes and self._solid_overlap(self.world_shape(board), tool):
                return None
        return [(scope, own) for scope, own in scopes.values()
                if any(self._solid_overlap(self.world_shape(board), tool) for board in own)]

    def _solid_part(self, op, boards, cut, outside):
        whole_scope = self._solid_whole_scopes(op, boards) if outside and cut else None
        consumed = [boards[0]] if whole_scope and op["kind"] == "subtract" else (
            [] if whole_scope else boards if op["kind"] != "trim" else boards[1:])
        # A LinearPattern cannot hide one occurrence independently. Keep the
        # underlying stock and spacing live in a Point row if only part is used.
        removed = {board.BodyId for board in consumed}
        rows = {board.arr for board in consumed if self.board(board).is_linear_station}
        for row in rows:
            if any(board.BodyId not in removed for board in self.draft_row_members(row)):
                self.convert_linear_to_point(row)
        if rows:
            boards = [self.body(bid) for bid in op["targets"]]
            consumed = [board for board in boards if board.BodyId in removed]
        if whole_scope:
            ids = [[board.BodyId for board in own] for _, own in whole_scope]
            for (scope, _), own in zip(whole_scope, ids):
                self._solid_outside_cut(op, [boards[0], *map(self.body, own)], scope)
            if op["kind"] == "subtract":
                self._solid_consume(boards[0])
            self._solid_promote_rows(consumed)
            return
        native = [board for board in boards if not self.board(board).is_station]
        owner = native[0].getParentGeoFeatureGroup() if native and _same_parent(native) and not outside else None
        inputs = [self._solid_station(board, owner) if self.board(board).is_station
                  else self._solid_native_link(board, owner) for board in boards]
        outputs = self._solid_part_results(op, inputs, owner)
        receivers = boards[1:] if cut else boards[:1]
        for board, upstream in zip(receivers, outputs):
            result = self._solid_output_body(upstream, board, owner)
            home = self.assembly_of(board)
            if home is not None and home.TypeId == "App::DocumentObjectGroup" and not outside:
                home.addObject(result)
                self.bind_assembly_member(result, home)
            if op.get("inside") or op["kind"] == "trim":      # from outside the other side of a pair stays as it was
                self._solid_mirrors_follow(board, result, inputs[0], kind=op["kind"])
        for board in consumed:
            self._solid_consume(board)
        self._solid_promote_rows(consumed)

    def _solid_mirrors_follow(self, old, result, cutter, *, kind="trim"):
        """A mirror copies what its source is now (A73): a cut board's mirrors read the cut result, not the board it replaced.
        Not when the cutter stands on the mirror (a rail drawn on the mirror's face): the mirror would then wait for a
        cut that waits for the mirror. That mirror stays whole, and the rail can cut it on its own (H685, H753)."""
        built_on = set(cutter.OutListRecursive)
        for mirror in self.doc.Objects:
            if mirror.TypeId == "Part::Mirroring" and mirror.Source == old:
                if mirror in built_on:
                    tail = f"; trim {mirror.Label} separately to cut it" if kind == "trim" else ""
                    self.add_status_note(f"{mirror.Label} stayed whole because the cutter is built on it{tail}")
                else:
                    mirror.Source = result

    def _solid_promote_rows(self, consumed):
        for row in {board.arr for board in consumed if self.board(board).is_station}:
            if (remaining := list(self.draft_row_members(row))) and not any(
                    member.BodyId == row.SSSource for member in remaining):
                row.SSSource = remaining[0].BodyId

    def _solid_outside_tool(self, tool, frame, owner):
        """A cutter as an outside cut reads it: a link standing where it stands, kept in the row's frame."""
        placed = self.doc.addObject("App::Link", "OutsideSolidCutter")
        if owner is not None:
            owner.addObject(placed)
        placed.LinkedObject = tool
        self.follow_frame(placed, frame, self._parent_placement(tool).multiply(tool.Placement))
        add_props(placed, SSRole="solid-support")
        placed.Visibility = False
        return placed

    def _solid_mirrored_tool(self, tool, scope):
        """A cutter for the mirrored side of a pair (None for anything else): turned over to the original's side, where it
        follows the original, and reflected live from there, so the cut stays with its side wherever the pair goes."""
        mirrors, original = mirror_chain(scope) if self.board(scope).is_mirror else ([], None)
        if not mirrors:
            return None
        for mirror in mirrors:
            over = self.doc.addObject("Part::Mirroring", "CutterTurnedOver")
            if (owner := mirror.getParentGeoFeatureGroup()) is not None:
                owner.addObject(over)
            over.Source, over.Base, over.Normal = tool, mirror.Base, mirror.Normal
            set_label(over, f"{tool.Label} (turned over)")
            add_props(over, SSRole="solid-support")
            tool.Visibility = over.Visibility = False
            tool = over
        placed = self.doc.addObject("Part::Compound", "OutsideSolidCutter")    # not a link: a mirror reads a moved link where it was
        placed.Links = [tool]
        self.follow_frame(placed, original, App.Placement())
        set_label(placed, tool.Label)
        add_props(placed, SSRole="solid-support")
        image = self.reflected_tool(placed, scope)
        add_props(image, SSRole="solid-support")
        return image

    def _solid_outside_cut(self, op, boards, scope):
        frame = self._outside_frame(scope)
        owner = frame.getParentGeoFeatureGroup()
        cutter = boards[0]
        tool = self._solid_station(cutter, owner) if self.board(cutter).is_station else self._solid_native_link(cutter, owner)
        base = self._outside_input(scope, frame)
        self.doc.recompute()
        placed_tool = self._solid_mirrored_tool(tool, scope) or self._solid_outside_tool(tool, frame, None)
        result = self._solid_native(op, [placed_tool, base], owner)
        result.SSRole = "outside-feature"
        self._tag_outside_scope(result, scope)
        self.doc.recompute()
        self._solid_check(op, result, single=False)
        for board in boards[1:]:
            pieces = len(self.world_shape(board).Solids)
            if pieces != 1:
                what = f"split {board.Label} in two" if pieces > 1 else f"not leave a valid solid for {board.Label}"
                raise OpError(f"{op['kind'].title()} would {what}", about=[board.BodyId])
        result.Visibility = True

    @contextmanager
    def row_trims_kept(self, op):
        """Around an action: a trim across a whole row is one cut on the row, so a copy that leaves the row (made unique,
        detached, turned alone) would leave its trim behind. It gets the same trim, made on it where it stands."""
        cuts = [] if op["type"] in IN_PLACE or op["type"] == "solid" else [
            o for o in self.doc.findObjects(Type="Part::Cut")
            if getattr(o, "SSRole", "") == "outside-feature" and not is_outside_edit(o) and o.Tool is not None]
        saved, stood = [], {}
        bodies = self.bodies() if cuts else {}
        for cut in cuts:
            placed = cut.Tool.Links if cut.Tool.TypeId == "Part::Compound" else [cut.Tool]
            if op["type"] in ("make_unique", "delete", "detach"):       # these move nothing
                stood.update({o.Name: o.Placement for o in placed if hasattr(o, "SSLocalPlacement")})
            inside = [b for b, o in bodies.items() if self.outside_scope(o) == cut.SSOutsideScope]
            by = [o.SSTrimBy for o in placed if getattr(o, "SSTrimBy", "")]
            saved.append((cut.Name, cut.Label, cut.SSOp, [(getattr(o, "LinkedObject", None) or o).Name for o in placed], inside,
                          by if len(by) == len(placed) else [],
                          # a mirrored side's cutter is reflected in the mirror, and goes when it does: its shape now;
                          # so does a shape a copy kept (H872)
                          self._native_world_shape(cut.Tool).copy() if cut.Tool.TypeId == "Part::Mirroring"
                          or any(getattr(o, "SSRole", "") == "cutter-kept" for o in placed) else None))
        yield
        if not saved:
            return
        self._drop_trims_of_nothing([name for name, *_ in saved])
        self.doc.recompute()
        for name, was in stood.items():     # a row whose first copy left is measured from the next one: its cutters stay put
            placed = self.doc.getObject(name)
            if placed is not None and not placed.Placement.isSame(was, 1e-9):
                placed.SSLocalPlacement = placed.SSLocalPlacement.multiply(placed.Placement.inverse()).multiply(was)
        self.doc.recompute()
        bodies = self.bodies()
        for name, label, oid, tools, inside, by, shape in saved:
            cut = self.doc.getObject(name)
            tools = [t for t in map(self.doc.getObject, tools) if t is not None]
            for bid in inside:
                board = bodies.get(bid)
                if board is None or cut is not None and self.outside_scope(board) == cut.SSOutsideScope:
                    continue
                if by and all(b in bodies for b in by):          # a trim of boards still here: made again (H784)
                    if any(self._solid_overlap(self.world_shape(bodies[b]), self.world_shape(board)) for b in by):
                        self.trim_boards({"id": oid, "targets": [*by, bid], "cutters": len(by)})
                elif shape is not None:
                    if self._solid_overlap(shape, self.world_shape(board)):
                        self._trim_keep_shape({"id": oid}, board, shape, label)
                elif hits := [t for t in tools if self._solid_overlap(self._native_world_shape(t), self.world_shape(board))]:
                    self._solid_trim_again(board, hits, label, oid)
                bodies = self.bodies()      # a trim made again may have changed the boards

    def _drop_trims_of_nothing(self, names):
        """The copy these trims were on top of is gone (made unique, deleted): so are they, with what only they read."""
        cuts = [cut for n in names if (cut := self.doc.getObject(n)) is not None and cut.SSOutsideScope is None]
        self.drop_unread(cuts)

    def _solid_trim_again(self, board, tools, label, oid):
        """A row's trim on a board that left the row: on a linked copy an outside cut that follows the cutter, in a board
        of its own a step that keeps the cutter's shape."""
        scope = self.outside_scope(board)
        op = {"id": oid, "type": "solid", "kind": "trim", "targets": ["", board.BodyId]}
        if scope is not None:
            frame = self._outside_frame(scope)
            owner = frame.getParentGeoFeatureGroup()
            base = self._outside_input(scope, frame)
            tool = self._solid_compound([self._solid_outside_tool(t, frame, owner) for t in tools], owner)
            tool.Visibility = False
            result = self._solid_native(op, [tool, base], owner, tool=tool)
            result.SSRole = "outside-feature"
            self._tag_outside_scope(result, scope)
            result.Visibility = True
        else:
            body, frame = self.edit_frame(board)
            read_whole = self._solid_cuts_reading(board)
            kept = self.doc.addObject("Part::Feature", "KeptCutter")
            kept.Shape = frame.shape(Part.makeCompound([self._native_world_shape(t) for t in tools]))
            kept.Label, kept.Visibility = f"{label} cutter (kept)", False
            add_props(kept, SSRole="cutter-kept")
            grain = self.grain_local(body)
            result = body.newObject("PartDesign::Boolean", "SolidBoolean")
            result.setObjects([kept])
            result.Type = 1
            result.Refine = True
            add_props(result, SSOp=oid)
            self.set_tip(body, result)
            body.SSGrain = grain
            self.doc.recompute()
            self._solid_keep_what_cuts_lost(read_whole)
        set_label(result, label)
        self.doc.recompute()
        pieces = len(self.world_shape(board).Solids)
        if pieces != 1:
            raise OpError(f"The trim on {board.Label} would " + ("split it in two" if pieces else "leave nothing of it"),
                          about=[board.BodyId])

    def _solid_cuts_reading(self, board):
        """[(cut name, its cutter's shape)] for every cut `board` makes in another board."""
        return [(o.Name, o.Tool.Shape.copy()) for o in self.doc.findObjects(Type="Part::Cut")
                if getattr(o, "SSRole", "") and getattr(o, "SSOp", "")
                and o.Tool is not None and (o.Tool == board or board in o.Tool.OutListRecursive)]

    def _solid_keep_what_cuts_lost(self, cuts):
        """A board cut others whole, before its row was trimmed (a tenon in its mortise). Now the trim is in the board
        itself, so what those cuts lost by it is cut as a fixed piece, and the boards they cut stay as they are."""
        for name, was in cuts:
            cut = self.doc.getObject(name)
            lost = was.cut(cut.Tool.Shape)
            if not lost.Solids or lost.Volume < 1e-6:
                continue
            owner = cut.getParentGeoFeatureGroup()
            kept = self.doc.addObject("Part::Feature", "KeptCutter")
            if owner is not None:
                owner.addObject(kept)
            kept.Shape = lost
            kept.Label, kept.Visibility = f"{cut.Label} cutter (kept)", False
            add_props(kept, SSRole="cutter-kept")
            first = self._solid_native({"id": cut.SSOp, "type": "solid", "kind": "trim"}, [kept, cut.Base], owner)
            first.SSRole = cut.SSRole
            if getattr(cut, "SSOutsideScope", None) is not None:
                self._tag_outside_scope(first, cut.SSOutsideScope)
            cut.Base = first

    def _solid_in_row(self, op, boards, cut):
        station = boards[0]
        if (not self.board(station).is_station or station._part is None or
                not all(self.board(b).is_station and b.arr == station.arr and b.slot_idx == station.slot_idx
                        for b in boards)):
            raise OpError("enter one component to use Solid Tools on its definition", about=op["targets"])
        definitions = [self.definition(board) for board in boards]
        owner = station.arr.Base
        outputs = self._solid_part_results(op, definitions, owner)
        keep = definitions[1:] if cut else definitions[:1]
        remove = definitions if op["kind"] != "trim" else definitions[1:]
        replacements = {dfn.Name: self._solid_output_body(upstream, dfn, owner, component_part=True).Name
                        for dfn, upstream in zip(keep, outputs)}
        entries = self.draft_entries(station.arr)
        removed_names = {dfn.Name for dfn in remove}
        changed = []
        for entry in entries:
            parts = entry.get("parts", ())
            for part in parts:
                name = part["body_name"]
                if name in replacements:
                    part["body_name"] = replacements[name]
                    changed.append(part["id"])
                elif name in removed_names:
                    part["solid_consumed"] = True
                    changed.append(part["id"])
            active = [part["id"] for part in parts if not part.get("solid_consumed") and not part.get("deleted")]
            if active and entry["id"] not in active:
                if entry["id"] == station.arr.SSSource:
                    station.arr.SSSource = active[0]
                entry["id"] = active[0]
        self._set_draft_entries(station.arr, entries)
        for dfn in remove:
            self._solid_consume(dfn)
        return changed

    def _solid_in_links(self, op, boards, cut):
        """A single copied component uses separate placed links to each shared definition."""
        old = [self.definition(board) for board in boards]
        anchor = boards[0].Placement
        relative = [anchor.inverse().multiply(board.Placement) for board in boards]
        if len(set(dfn.Name for dfn in old)) != len(boards):
            raise OpError("enter a component to edit different board definitions", about=op["targets"])
        families = {}
        for obj in self.bodies().values():
            if (oref := self.board(obj)).is_link and oref.definition in old:
                families.setdefault(oref.definition.Name, []).append(obj)
        inputs = [self._solid_placed_link(dfn, None, pose) for dfn, pose in zip(old, relative)]
        outputs = self._solid_part_results(op, inputs, None)
        keep = list(range(1, len(boards))) if cut else [0]
        for i, output in zip(keep, outputs):
            placed = self._solid_placed_link(output, None, relative[i].inverse(), follow=True)
            base = self._solid_compound([placed], None, force=True)
            result = self._solid_output_body(base, old[i], None)
            result.SSRole = "definition"
            if "SSAssemblyOffset" in old[i].PropertiesList:
                add_props(result, SSAssemblyOffset=old[i].SSAssemblyOffset)
            result.Visibility = False
            self.group("ComponentDefinitions", "Component definitions").addObject(result)
            for instance in families[old[i].Name]:
                self.point_link(instance, result)
        consume = ([0] if op["kind"] == "subtract" else [] if op["kind"] == "trim"
                   else range(1, len(boards)))
        for i in consume:
            for instance in families[old[i].Name]:
                self._solid_consume(instance)
        return list(dict.fromkeys(bid for family in families.values() for bid in (o.BodyId for o in family)))

"""Solid tools (I95). One native Boolean, with editable source features retained in its dependency tree."""
import FreeCAD as App

from common import OpError, V, add_props
from naming import set_label

CONTRACT = {
    "type": "solid",
    "fields": {
        "kind": {"kind": "string", "choices": ["union", "subtract", "intersect", "trim"]},
        "targets": {"kind": "[string]"},
        "inside": {"kind": "bool", "required": False, "default": False},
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
    def op_solid(self, op):
        ids = op["targets"]
        if len(ids) < 2 or len(set(ids)) != len(ids):
            raise OpError("select at least two different boards for Solid Tools", about=ids)
        boards = [self.body(bid) for bid in ids]
        kind = op["kind"]
        shapes = [self.world_shape(board) for board in boards]
        if not all(_valid_solid(shape) for shape in shapes):
            raise OpError("Solid Tools needs boards with valid solids", about=ids)
        cut = kind in ("subtract", "trim")
        cutter, receivers = (boards[0], boards[1:]) if cut else (None, boards[:1])
        if kind == "union" and self._solid_disjoint(shapes):
            return self._solid_component(op, boards)

        if op.get("inside"):
            if any(self.is_array_member(board) for board in boards):
                return self._solid_in_row(op, boards, cut)
            if all(board.TypeId == "App::Link" for board in boards):
                return self._solid_in_links(op, boards, cut)

        outside = not op.get("inside") and any(self.outside_scope(board) is not None for board in boards)
        if not outside and kind != "trim" and len(receivers) == 1 and all(
                self.is_pd_body(board) and board.getParentGeoFeatureGroup() is None for board in boards):
            self._solid_pd(op, receivers[0], [cutter] if cut else boards[1:])
        else:
            self._solid_part(op, boards, cut, outside)
        return ids

    def _solid_component(self, op, boards):
        """A disjoint Union groups the inputs, including any complete assemblies or rows."""
        ids = op["targets"]
        selected = set(ids)
        nodes = {}
        for board in boards:
            node = board
            if self.is_array_member(board):
                row = board.arr
                if all(member.BodyId in selected for member in self.draft_row_members(row)):
                    node = self._outside_frame(row)
            if not self.is_array_member(node) and not op.get("inside"):
                while (home := self.assembly_of(node)) is not None and all(
                        member.BodyId in selected for member in self.assembly_leaf_members(home)):
                    node = home
            nodes[node.Name] = node
        nodes = list(nodes.values())
        if any(self.is_array_member(node) for node in nodes) or not _same_parent(nodes):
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
                self.clear_motion(node, "Base" if self.is_mirror(node) else "Placement.Base", self.assembly_pose(home))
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

    @staticmethod
    def _solid_check(op, result, *, single=True):
        shape = result.Shape
        kind = op["kind"]
        if kind == "intersect" and (shape.isNull() or not shape.Solids):
            raise OpError("the selected boards have no solid overlap", about=op["targets"])
        if not result.isValid() or not _valid_solid(shape) or (single and len(shape.Solids) != 1):
            raise OpError(f"{kind.title()} would not leave a valid solid", about=op["targets"])

    def _solid_consume(self, obj):
        if self.is_array_member(obj):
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
        row = member.arr
        host = self._outside_frame(row)
        native = row.BaseFeature if self.is_linear_row(row) else member.LinkedObject
        stencil = self.doc.addObject("App::Link", "StationStock")
        home = host.getParentGeoFeatureGroup()
        if home is not None:
            home.addObject(stencil)
        stencil.LinkedObject = native
        stencil.Placement = member.Placement
        local = self.draft_slot_local_placement(row, member.slot_idx, member._entry)
        offset = member.Placement.Base - host.Placement.multiply(local).Base
        self._bind_external_to_draft_row(stencil, row, member.SSArrayIndex, member._entry.get("station", ""),
                                         extra_offset=offset, nudge=member.SSArrayNudge)
        add_props(stencil, SSRole="solid-support")
        stencil.Visibility = False
        stencil = self._solid_native_link(stencil, owner)
        tip = self.outside_tip(row)
        if tip is None and self.is_linear_row(row) and host.Tip != row:
            tip = host
        return self._solid_filter(self._solid_native_link(tip, owner), stencil, owner) if tip is not None else stencil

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
            raise OpError(f"{op['kind'].title()} would not leave one valid solid per board", about=op["targets"])
        outputs = []
        for stock, offset in zip(stocks, offsets):
            piece = self._solid_filter(result, stock, owner)
            link = self._solid_shifted_link(piece, owner, -offset)
            output = self._solid_compound([link], owner, force=True)
            output.Visibility = False
            outputs.append(output)
        self.doc.recompute()
        for output in outputs:
            self._solid_check(op, output)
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
        source_parent = self._parent_placement(original) if not self.is_array_member(original) else App.Placement()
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

    def _solid_part(self, op, boards, cut, outside):
        scope = self.outside_scope(boards[1]) if outside and cut else None
        whole_scope = scope is not None and self.outside_scope(boards[0]) != scope and all(
            self.outside_scope(board) == scope for board in boards[1:])
        if whole_scope:
            selected = {board.BodyId for board in boards[1:]}
            tool = self.world_shape(boards[0])
            for board in self.bodies().values():
                if board.BodyId in selected or self.outside_scope(board) != scope:
                    continue
                shape = self.world_shape(board)
                if shape.BoundBox.intersect(tool.BoundBox) and shape.common(tool).Volume > 1e-6:
                    whole_scope = False
                    break
        consumed = [boards[0]] if whole_scope and op["kind"] == "subtract" else (
            [] if whole_scope else boards if op["kind"] != "trim" else boards[1:])
        # A LinearPattern cannot hide one occurrence independently. Keep the
        # underlying stock and spacing live in a Point row if only part is used.
        removed = {board.BodyId for board in consumed}
        rows = {board.arr for board in consumed if self.is_array_member(board) and self.is_linear_row(board.arr)}
        for row in rows:
            if any(board.BodyId not in removed for board in self.draft_row_members(row)):
                self.convert_linear_to_point(row)
        if rows:
            boards = [self.body(bid) for bid in op["targets"]]
            consumed = [board for board in boards if board.BodyId in removed]
        if whole_scope:
            self._solid_outside_cut(op, boards, scope)
            self._solid_promote_rows(consumed)
            return
        native = [board for board in boards if not self.is_array_member(board)]
        owner = native[0].getParentGeoFeatureGroup() if native and _same_parent(native) and not outside else None
        inputs = [self._solid_station(board, owner) if self.is_array_member(board)
                  else self._solid_native_link(board, owner) for board in boards]
        outputs = self._solid_part_results(op, inputs, owner)
        receivers = boards[1:] if cut else boards[:1]
        for board, upstream in zip(receivers, outputs):
            result = self._solid_output_body(upstream, board, owner)
            home = self.assembly_of(board)
            if home is not None and home.TypeId == "App::DocumentObjectGroup" and not outside:
                home.addObject(result)
                self.bind_assembly_member(result, home)
        for board in consumed:
            self._solid_consume(board)
        self._solid_promote_rows(consumed)

    def _solid_promote_rows(self, consumed):
        for row in {board.arr for board in consumed if self.is_array_member(board)}:
            if (remaining := list(self.draft_row_members(row))) and not any(
                    member.BodyId == row.SSSource for member in remaining):
                row.SSSource = remaining[0].BodyId

    def _solid_outside_cut(self, op, boards, scope):
        frame = self._outside_frame(scope)
        owner = frame.getParentGeoFeatureGroup()
        cutter = boards[0]
        tool = self._solid_station(cutter, owner) if self.is_array_member(cutter) else self._solid_native_link(cutter, owner)
        base = self._outside_input(scope, frame)
        placed_tool = self.doc.addObject("App::Link", "OutsideSolidCutter")
        placed_tool.LinkedObject = tool
        self.doc.recompute()
        pose = self._parent_placement(tool).multiply(tool.Placement)
        self._bind_outside_placement(placed_tool, frame, pose)
        add_props(placed_tool, SSRole="solid-support")
        placed_tool.Visibility = False
        result = self._solid_native(op, [placed_tool, base], owner)
        result.SSRole = "outside-feature"
        self._tag_outside_scope(result, scope)
        self.doc.recompute()
        self._solid_check(op, result, single=False)
        for board in boards[1:]:
            if len(self.world_shape(board).Solids) != 1:
                raise OpError(f"{op['kind'].title()} would not leave a valid solid for {board.Label}", about=[board.BodyId])
        if op["kind"] == "subtract":
            self._solid_consume(cutter)
        result.Visibility = True

    def _solid_in_row(self, op, boards, cut):
        station = boards[0]
        if (not self.is_array_member(station) or station._part is None or
                not all(self.is_array_member(b) and b.arr == station.arr and b.slot_idx == station.slot_idx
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
            if obj.TypeId == "App::Link" and self.definition(obj) in old:
                families.setdefault(self.definition(obj).Name, []).append(obj)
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
                instance.LinkedObject = result
        consume = ([0] if op["kind"] == "subtract" else [] if op["kind"] == "trim"
                   else range(1, len(boards)))
        for i in consume:
            for instance in families[old[i].Name]:
                self._solid_consume(instance)
        return list(dict.fromkeys(bid for family in families.values() for bid in (o.BodyId for o in family)))

"""Mirrored copies (Part::Mirroring) and mirror groups (A11b, T26).

Auto-discovered `MirrorActions`: linked sources need a compound wrapper to preserve placement; always use
`mirror_source()` rather than assuming `.Source` is the board. Moving the mirror plane itself is not implemented."""
import FreeCAD as App
from board_kinds import is_array_assembly
from common import OpError, add_props, board_label, unit, vec
from naming import set_label


CONTRACT = {
    "type": "mirror",
    "fields": {
        "targets": {"kind": "[string]"},
        "plane": {"kind": "FacePlane"},
        "replace": {"required": False, "kind": "bool", "default": False},
        "new_ids": {"required": False, "kind": "[string]"},
        "group": {"required": False, "kind": "string"},
    },
    "refers_to": ["targets"],
    "creates": ["id", "new_ids", "group"],
    "tool": "viewport/tools/move_tool.gd",
}


class MirrorActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    def placed_source(self, src, owner=None):
        """What an object in the container `owner` (None: the document) reads for `src`: the board itself, or a hidden
        link standing where it stands when it's a copy in a row or in another container."""
        ref = self.board(src)
        if ref.is_station:
            lo = ref.native_source_object
            link = self.new_link(lo, "", src.Placement, array=src.arr.Name, index=src.SSArrayIndex)
            link.SSRole = "source"
            link.Visibility = False
            add_props(link, SSMirrorOf=src.BodyId)
            link.LinkTransform = ref.is_pattern_station     # a feature in the row's Body has a place of its own in it
            # A part of a row's component sits off the station's origin by its own place in the component (move.py
            # does the same for a copied station's pieces); without it the mirror lands at the component's corner.
            if not self.follow_row_part(link, src):
                extra = src.arr.Placement.Rotation.multVec(lo.Placement.Base) if src._part is not None else None
                self.follow_row_slot(link, src.arr, src.SSArrayIndex, src._entry.get("station", ""), extra_offset=extra)
            src = link
        parent = src.getParentGeoFeatureGroup()
        if parent != owner:
            # An App::Link can reach across a Part boundary; it reads the board's resulting placement.
            link = self.new_link(src, "", App.Placement())
            link.SSRole = "mirror-placed-source"
            if owner is not None:
                owner.addObject(link)
            self.bind_placed_mirror_link(link)
            link.Visibility = False
            src = link
        return src

    def refresh_row_mirrors(self):
        """After every native op: the mirror image of a copy in a one-Body row reads the board as its pattern repeats it,
        whose last feature changes with each cut or pull. Returns the BodyIds of the images that changed."""
        changed = []
        links = [o for o in self.doc.findObjects(Type="App::Link") if getattr(o, "SSMirrorOf", "")]
        boards = self.bodies() if links else {}
        for link in links:
            of = boards.get(link.SSMirrorOf)
            if of is None or not self.board(of).is_pattern_station:
                continue
            now = of.arr.BaseFeature
            if link.LinkedObject is not now or not link.LinkTransform:
                link.LinkedObject, link.LinkTransform = now, True
                changed += [o.BodyId for o in link.InListRecursive if getattr(o, "SSRole", "") == "body"]
        if changed:
            self.doc.recompute()
        return changed

    def follow_row_part(self, link, member):
        """`link` stands where a board of a repeated group does, through the row's turns and the group's own changes:
        the first copy, or any at a station point. False for another, which follows its slot alone."""
        arr, station = member.arr, member._entry.get("station", "")
        slot = ""
        if station:
            at = "; ".join(f"{station}.{C}" for C in "XYZ")
            slot = f" * create(<<placement>>; create(<<vector>>; {at}); create(<<rotation>>; 0; 0; 0))"
        elif not self.draft_slot_local_placement(arr, member.slot_idx, member._entry).isIdentity(1e-9):
            return False
        if member._part is None:
            return False
        link.setExpression("Placement", f"{arr.Name}.Placement{slot} * href({member.LinkedObject.Name}.Placement)")
        return True

    def mirror_input(self, src, label, owner=None):
        """What a Part::Mirroring reads for `src`. Released FreeCAD 1.1 (checked on 1.1.3 and 1.1.4) mirrors an
        App::Link as if it had no placement: the copy lands where the component's own shape would mirror to,
        and it doesn't follow when the instance moves. A Part::Compound of the instance carries the placement,
        so instances are mirrored through one. An enclosed board crossing a container boundary also
        needs a placed link because the enclosing Part's placement is absent from its own shape."""
        src = self.placed_source(src, owner)
        if not self.board(src).is_instance:
            return src
        c = self.doc.addObject("Part::Compound", "MirrorInput")
        if owner is not None:
            owner.addObject(c)
        c.Links = [src]
        c.Label = f"{label} (placed)"
        c.Visibility = False
        add_props(c, SSRole="mirror-input")
        return c

    @staticmethod
    def bind_placed_mirror_link(link):
        """Rebind the world shape when the original board leaves its native container."""
        def placement_terms(obj):
            terms = []
            while obj is not None:
                terms.insert(0, f"href({obj.Name}.Placement)")
                obj = obj.getParentGeoFeatureGroup()
            return terms

        terms = placement_terms(link.LinkedObject)
        owner_terms = placement_terms(link.getParentGeoFeatureGroup())
        if owner_terms:
            terms.insert(0, f"minvert({' * '.join(owner_terms)})")
        link.setExpression("Placement", " * ".join(terms))

    def new_mirror_group(self, aid, targets):
        group = self.doc.addObject("App::DocumentObjectGroup", "MirrorGroup")
        group.Label = f"Mirrored {', '.join(targets)}"
        add_props(group, SSRole="assembly", AssemblyId=aid, SSKind="mirror")
        return group

    def settle_mirror_group(self, group):
        """A mirror group with no mirrored copy left in it is a plain group."""
        if getattr(group, "SSKind", "") == "mirror" and not any(
                self.board(o).is_mirror_image for o in self.assembly_members(group)):
            group.SSKind = ""

    def mirror_component(self, source, copies, outer, op_id):
        """A51: keep the board and its piece in their own component on each side of the mirror."""
        aid = self.linked_pull_id("assembly", op_id, source.AssemblyId)
        if aid in self.assemblies():
            raise OpError(f"assembly '{aid}' already exists", about=list(copies))
        component = self.doc.addObject("App::DocumentObjectGroup", "Assembly")
        component.Label = source.Label
        add_props(component, SSRole="assembly", AssemblyId=aid)
        if piece := copies.get(getattr(source, "SSPulledPiece", "")):
            add_props(component, SSPulledPiece=piece.BodyId)
        for bid, mirror in copies.items():
            parent = getattr(self.body(bid), "SSPulledFrom", "")
            if parent in copies:
                add_props(mirror, SSPulledFrom=copies[parent].BodyId)
            component.addObject(mirror)
        if self.assembly_of(source) is None:
            outer.addObject(source)
        outer.addObject(component)
        anchor = copies.get(getattr(source, "SSAnchor", ""))
        self.place_assembly(component, anchor.BodyId if anchor is not None else "")

    def op_mirror(self, op):
        """Mirrored copy across a plane, kept live: it follows every later edit of its source (FreeCAD Part Mirror)."""
        inside = self.mirror_in_row(op)              # A73: inside a row of a board and its pieces, on every copy
        if inside is not None:
            return inside
        p = vec(op["plane"]["point"])
        n = unit(vec(op["plane"]["normal"]))
        replace = bool(op.get("replace", False))      # flip the board itself instead of making a copy
        new_ids = list(op.get("new_ids", []))
        changed = []
        assemblies = set()
        group = None
        components = {}
        sources = {bid: self.body(bid) for bid in op["targets"]}
        if not replace:
            homes = dict.fromkeys(self.assembly_of(src) for src in sources.values())
            aid = op.get("group")
            if aid and list(homes) == [None]:
                group = self.new_mirror_group(aid, op["targets"])
            for home in homes:
                if home is None or not self.is_pulled_component(home):
                    continue
                parent = self.assembly_of(home)
                if not all(member.BodyId in sources for member in self.assembly_members(home)):
                    continue
                if getattr(parent, "SSKind", "") == "mirror" or (parent is None and aid):
                    components[home] = {}
            if aid and any(self.assembly_of(home) is None for home in components):
                group = self.new_mirror_group(aid, op["targets"])
        for t, src in sources.items():
            nid = t if replace else (new_ids.pop(0) if new_ids else f"{t}_m")
            if nid in self.bodies() and not replace:
                raise OpError(f"body id '{nid}' already exists", about=[nid])
            label = src.Label if replace else board_label(nid)
            if replace:
                src.SSRole = "source"
                src.Label = f"{t} (unflipped)"
                src.Visibility = False
            home = self.assembly_of(src)
            if is_array_assembly(home):     # a row's station (H665's Part rows): no group to put the mirror in
                home = None
            owner = home if getattr(home, "TypeId", "") == "App::Part" and home not in components else None
            m = self.doc.addObject("Part::Mirroring", "Mirror")
            if owner is not None:
                owner.addObject(m)
                inverse = owner.getGlobalPlacement().inverse()
                m.Base = inverse.multVec(p)
                m.Normal = inverse.Rotation.multVec(n)
            else:
                m.Base = p
                m.Normal = n
            m.Source = self.mirror_input(src, nid, owner)
            set_label(m, label)
            add_props(m, BodyId=nid, SSRole="body", Replaced=replace,
                      SSHidden=bool(getattr(src, "SSHidden", False)) if replace else False)
            if replace and getattr(src, "SSPulledFrom", ""):
                add_props(m, SSPulledFrom=src.SSPulledFrom)
            self.doc.recompute()
            if m.Shape.isNull() or not m.Shape.Solids:
                raise OpError(f"could not mirror '{t}'", about=[t])
            if home in components:
                components[home][t] = m
            elif group is not None and home is None:
                if self.board(src).is_station:
                    prev = getattr(group, "SSExtraMembers", "")
                    ids = [x for x in prev.split(",") if x]
                    if src.BodyId not in ids:
                        ids.append(src.BodyId)
                    if hasattr(group, "SSExtraMembers"):
                        group.SSExtraMembers = ",".join(ids)
                    else:
                        add_props(group, SSExtraMembers=",".join(ids))
                else:
                    for other in src.InList:
                        if other.TypeId == "App::DocumentObjectGroup":
                            other.removeObject(src)
                    group.addObject(src)
                group.addObject(m)
                assemblies.add(group)
            elif home is not None:
                home.addObject(m)    # a mirror (or a flipped board) stays in its assembly
                if self.assembly_pose(home) is not None:
                    assemblies.add(home)
            changed.append(nid)
        for home, copies in components.items():
            self.mirror_component(home, copies, self.assembly_of(home) or group, op["id"])
        for assembly in assemblies:
            self.place_assembly(assembly)
        return changed

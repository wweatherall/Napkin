"""Trim that leaves the boards it cuts as they were (H784, T557): sizes, ties and links stay, and the cut is a later step.

A `solid` Trim that says how many of its first boards cut (`cutters`, sent since H784) comes here; one without it is made
as before (solid_tools.py), so older files rebuild the same. Each board losing material is cut where that suits its kind:
- a board of its own gets one more step in its own Body, `Trim by <cutter>`, a PartDesign Boolean: its own steps, sizes
  and ties are untouched beneath it (William, 2026-12-23).
- a linked copy, a row or a mirrored side gets one cut on top of that copy (an outside cut, A52): it stays linked, and
  has its own mortises. A row is cut once when everything its cutters meet in it was picked.
- a copy that can't have a cut of its own there (one rail of a row whose other rails are in the way too) is made unique
  first, and the board says so.
- the mirrored side of a pair whose original is trimmed in the same action follows the original (A73), and is cut on its
  own only where the reflection left something in the way. The two never share a cut: the mirror reads the original, so a
  shared one would wait for itself (H782's "The graph must be a DAG").

A cutter is read through a link that carries its board's ID (`SSTrimBy`) and the boards it cuts (`SSTrimOf`).
`refresh_trims` keeps the link where that board is after every action, whatever has become of it (copied, made unique,
put in a row); the link's place is a plain value, so what a cutter is attached to never adds a dependency (I125). A
cutter that is itself built from the board it cuts can't be read live: `_safe_step` reads it as it was before that, or
the cut keeps the shape the cutter has now and says so."""
from contextlib import contextmanager

import FreeCAD as App
import Part

from board_kinds import mirror_chain, mirror_plane_of, parent_placement
from common import NORMAL_TOL, OpError, TOL, add_props
from feature_stack import walk
from naming import set_label
from solid_tools import _valid_solid

SUPPORT = ("solid-support", "cutter-kept")
OWN = ("body", "deleted")    # a Body that is one board (deleted: one its mirrored copy still reads), not a shared one
TOO_SMALL = 1e-6         # mm³: an overlap below this is two boards touching


def trim_links(doc):
    return [o for o in doc.findObjects(Type="App::Link") if getattr(o, "SSTrimBy", "")]


def trimmed_ids(link):
    return [b for b in link.SSTrimOf.split(",") if b]


def world_place(obj):
    return parent_placement(obj).multiply(obj.Placement)


def _reads(obj, other):
    return obj is other or other in obj.OutListRecursive


def step_name(labels):
    return f"Trim by {labels[0]}" + (f" + {len(labels) - 1} more" if len(labels) > 1 else "")


class TrimActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    def trim_boards(self, op):
        """A Trim with `cutters` (see the module's docstring). Returns the BodyIds of every board picked."""
        ids, count = op["targets"], int(op["cutters"])
        if not 1 <= count < len(ids):
            raise OpError("Trim needs at least one board that cuts and one that loses material", about=ids)
        shapes = {bid: self.world_shape(self.body(bid)) for bid in ids}
        if not all(_valid_solid(shape) for shape in shapes.values()):
            raise OpError("Trim needs boards with valid solids", about=ids)
        cutters, targets = ids[:count], ids[count:]
        hits = {bid: [c for c in cutters if self._solid_overlap(shapes[c], shapes[bid])] for bid in targets}
        if not any(hits.values()):
            first = self.body(cutters[0]).Label
            names = self.body(targets[0]).Label if len(targets) == 1 else "any of the other boards"
            by = f"Nothing in {first}'s row overlaps" if count > 1 else f"{first} doesn't overlap"
            raise OpError(f"{by} {names}, so there is nothing to cut", about=ids)
        hits = {bid: by for bid, by in hits.items() if by}
        if op.get("inside"):
            return self._trim_shared(op, hits)
        images = [b for b in hits if self.board(self.body(b)).is_mirror]
        on_top = set(images)
        for bid, by in hits.items():
            board = self.body(bid)
            if not self.board(board).is_body:
                on_top.add(bid)
            elif bid not in images and not self._trim_stands_on_image(op, board, by):
                self._trim_step(op, board, by, [bid])
            else:
                on_top.add(bid)
        if images:                                       # what the original's trim has already cut in its reflection
            self.doc.recompute()
            for bid in images:
                shape = self.world_shape(self.body(bid))
                hits[bid] = [c for c in hits[bid] if self._solid_overlap(shapes[c], shape)]
        scopes = {}
        for bid, by in hits.items():
            board = self.body(bid)
            if by and bid in on_top:
                scope = self.outside_scope(board)
                scopes.setdefault(scope.Name, (scope, {}))[1][bid] = by
        for scope, picked in scopes.values():
            if self._trim_reaches_others(scope, picked, shapes):
                for bid, by in picked.items():
                    self.op_make_unique({"targets": [bid]})
                    self.add_status_note(f"{self.body(bid).Label} left its copies: only it was trimmed")
                    self._trim_step(op, self.body(bid), by, [bid])
            else:
                self._trim_on_top(op, scope, picked)
        self._trim_check(op, list(hits))
        return ids

    def _trim_stands_on_image(self, op, board, by):
        """Whether a cutter is built on the mirrored copy of `board` (a rail drawn on its face). Reflected, the cut would
        take away what that cutter stands on, so it is made on this side only and the copy stays whole (H685, H753)."""
        for image in self.mirror_images(board):
            cutters = [self.board(self.body(c)) for c in by]
            if any(_reads(c.obj.arr if c.is_station else c.obj, image) for c in cutters):
                self.add_status_note(f"{image.Label} stayed whole because the cutter is built on it"
                                     f"; trim {image.Label} separately to cut it")
                return True
        return False

    def _trim_reaches_others(self, scope, picked, shapes):
        """Whether a cut on the whole of `scope` would also cut a board of it that wasn't picked, or a cutter in it."""
        by = {c for cs in picked.values() for c in cs}
        for bid, board in self.bodies().items():
            if bid in picked or self.outside_scope(board) != scope:
                continue
            if bid in by or any(self._solid_overlap(self.world_shape(board), shapes[c]) for c in by):
                return True
        return False

    def _trim_check(self, op, trimmed):
        """Each trimmed board is still one piece, and still there."""
        self.doc.recompute()
        self.reseat_riders()
        for bid in trimmed:
            board = self.body(bid)
            pieces = len(self.world_shape(board).Solids)
            if pieces != 1:
                what = f"split {board.Label} in two" if pieces > 1 else f"cut {board.Label} away entirely"
                raise OpError(f"Trim would {what}", about=[bid])

    # ---------- the cutter a trim reads ----------
    def _trim_source(self, bid, now=None):
        """The object whose shape is board `bid` as it is in the model. A row's copy has none of its own: a stand-in is
        made for it, once (`now`, what a cut reads already, or another cut's, while it is still right)."""
        ref = self.board(self.body(bid))
        if not ref.is_station:
            return ref.outside_tip or ref.obj
        row, tip = ref.obj.arr, ref.outside_tip
        for made in [now] if now is not None else [o.LinkedObject for o in trim_links(self.doc) if o.SSTrimBy == bid]:
            reads = [made, *made.OutListRecursive]
            if (tip is None or tip in reads) and any(getattr(o, "SSStationBody", "") == bid
                                                     and getattr(o, "SSStationRow", "") == row.Name for o in reads):
                return made
        return self._solid_station(ref.obj, None)

    def _trim_link(self, bid, targets, source, owner=None):
        name = self.body(bid).Label                       # before the link: it answers to its board's ID until marked
        link = self.doc.addObject("App::Link", "TrimCutter")
        if owner is not None:
            owner.addObject(link)
        link.LinkedObject = source
        set_label(link, f"{name} (cutter)")
        add_props(link, SSRole="solid-support", SSTrimBy=bid, SSTrimOf=",".join(targets))
        link.Visibility = False
        return link

    # ---------- a step in a board of its own ----------
    def _trim_step(self, op, body, by, targets, sources=None):
        """One `Trim by ...` step at the end of `body`: what the boards `by` take off it. `sources`: the shared Bodies
        standing for them, when the cut is made inside a repeated component."""
        grain, before = self.grain_local(body), body.Tip
        tools = []
        for i, bid in enumerate(by):
            source = sources[i] if sources else self._safe_step(self._trim_source(bid), body)
            if source is None:
                name = self.body(bid).Label
                self.add_status_note(f"{body.Label}'s cut keeps {name}'s shape as it is now: {name} is trimmed by it too")
                tools.append(self._kept_shape(self._in_body(body, self.world_shape(self.body(bid))), name))
                continue
            link = self._trim_link(bid, targets, source)
            link.Placement = world_place(body).inverse().multiply(world_place(source))
            tools.append(link)
        cut = self._cut_step(op["id"], body, tools, step_name([self.body(b).Label for b in by]))
        self.doc.recompute()
        if not cut.isValid() or not _valid_solid(cut.Shape) or len(cut.Shape.Solids) != 1:
            left = before.Shape.cut(Part.makeCompound([t.Shape for t in tools]))
            what = f"split {body.Label} in two" if len(left.Solids) > 1 else (
                f"cut {body.Label} away entirely" if not left.Solids else f"not leave a valid solid in {body.Label}")
            raise OpError(f"Trim would {what}", about=targets)
        body.SSGrain = grain
        return cut

    def _cut_step(self, oid, body, tools, label):
        tip = body.Tip
        cut = body.newObject("PartDesign::Boolean", "Trim")
        cut.setObjects(tools)
        cut.Type, cut.Refine = 1, True
        set_label(cut, label)
        add_props(cut, SSOp=oid)
        body.Tip = tip                                  # `set_tip` carries the wood from the step shown until now
        self.set_tip(body, cut)
        return cut

    @staticmethod
    def _in_body(body, shape):
        """A world shape in `body`'s own frame."""
        shape = shape.copy()
        shape.transformShape(world_place(body).inverse().toMatrix(), True)
        return shape

    def _kept_shape(self, shape, name, owner=None):
        kept = self.doc.addObject("Part::Feature", "KeptCutter")
        if owner is not None:
            owner.addObject(kept)
        kept.Shape = shape
        kept.Label, kept.Visibility = f"{name} cutter (kept)", False
        add_props(kept, SSRole="cutter-kept")
        return kept

    def _safe_step(self, source, body):
        """`source`, unless it is built from `body`: FreeCAD can't make two boards from each other. Then the last step
        of it that isn't, if it cuts the same as the whole board does; else None."""
        if not _reads(source, body):
            return source
        if source.TypeId != "PartDesign::Body" or source.Tip is None:
            return None
        early = next((f for f in walk(source.Tip) if not _reads(f, body)), None)
        if early is None:
            return None
        if early is source.Tip:
            return early                                  # only its place follows `body`, and that isn't read
        own = body.Tip.Shape
        def bite(shape):
            shape = shape.copy()
            shape.transformShape(world_place(source).toMatrix(), True)
            return self._in_body(body, shape).common(own).Volume
        return early if abs(bite(early.Shape) - bite(source.Tip.Shape)) < 1e-3 else None

    def _trim_shared(self, op, hits):
        """Inside an entered row or a linked copy: the cut goes into the shared board, so every copy has it."""
        first = self.body(op["targets"][0])
        definitions = {bid: self.board(self.body(bid)).placed_definition for bid in op["targets"]}
        stations = [self.body(b) for b in op["targets"] if self.board(self.body(b)).is_station]
        if len({d.Name for d, _ in definitions.values() if d is not None}) != len(definitions) or stations and (
                len(stations) != len(definitions) or first._part is None
                or any(b.arr != first.arr or b.slot_idx != first.slot_idx for b in stations)):
            raise OpError("enter one component to use Trim on its boards", about=op["targets"])
        changed = []
        for bid, by in hits.items():
            body, place = definitions[bid]
            family = [b for b, o in self.bodies().items() if self.definition(o) == body]
            cut = self._trim_step(op, body, by, family, [definitions[c][0] for c in by])
            for link, cutter in zip(cut.Group, by):       # where the two stand to each other in this copy
                add_props(link, SSTrimShared=True)
                link.Placement = place.inverse().multiply(definitions[cutter][1])
            changed += family
        self._trim_check(op, list(hits))
        return changed

    # ---------- a cut on top of a copy, a row or a mirrored side ----------
    def _trim_on_top(self, op, scope, picked):
        frame = self._outside_frame(scope)
        owner = frame.getParentGeoFeatureGroup()
        base = self._outside_input(scope, frame)
        order = [c for c in op["targets"] if any(c in by for by in picked.values())]
        tools = []
        for cutter in order:
            source = self._trim_source(cutter)
            link = self._trim_link(cutter, [b for b, by in picked.items() if cutter in by], source, owner)
            self.follow_frame(link, frame, world_place(source))
            tools.append(link)
        self.doc.recompute()
        cut = self._trim_stack(op, scope, frame, base, tools)
        set_label(cut, step_name([self.body(c).Label for c in order]))

    def _trim_stack(self, op, scope, frame, base, tools):
        owner = frame.getParentGeoFeatureGroup()
        tool = self._solid_compound(tools, owner)
        result = self._solid_native({"id": op["id"], "type": "solid", "kind": "trim"}, [tool, base], owner, tool=tool)
        tool.Visibility = False
        result.SSRole = "outside-feature"
        self._tag_outside_scope(result, scope)
        result.Visibility = True
        return result

    # ---------- after every action ----------
    def refresh_trims(self):
        """Every trim's cutter where its board is now, seen from what it cuts. Returns the trimmed BodyIds."""
        links = trim_links(self.doc)
        if not links:
            return []
        bodies, changed, stay = self.bodies(), [], {}
        for link in links:
            if link.SSTrimBy not in bodies:
                continue                                  # the cutter is gone: its cut stays where it was
            if (shared := self._now_shared(link)) is not None:
                stay.setdefault(shared.Label, []).append(bodies[link.SSTrimBy].Label)
                changed += trimmed_ids(link)
                self.keep_trim(link)
                continue
            frame = self._trim_frame(link)
            if frame is None:
                continue
            old, source = link.LinkedObject, self._trim_source(link.SSTrimBy, link.LinkedObject)
            if old.isDerivedFrom("PartDesign::Feature"):  # the cutter as it was before the board it cuts trimmed it
                if source.TypeId == "PartDesign::Body" and old in source.Group:
                    body = next(o for o in link.InList if o.TypeId == "PartDesign::Boolean").getParentGeoFeatureGroup()
                    source = next((f for f in walk(source.Tip) if not _reads(f, body)), old)
                else:
                    source = old
            if source is not old and any(_reads(source, o) for o in link.InListRecursive):
                source = old                              # it has since been cut by what it cuts: read as it was before
            want = frame.inverse().multiply(world_place(source))
            prop = "SSLocalPlacement" if hasattr(link, "SSLocalPlacement") else "Placement"
            if source is old and want.isSame(getattr(link, prop), 1e-9):
                continue
            link.LinkedObject = source
            setattr(link, prop, want)
            if source is not old:
                self.drop_cutters([old])
            changed += trimmed_ids(link)
        for board, cutters in stay.items():
            more = f" and {len(cutters) - 1} more" if len(cutters) > 1 else ""
            self.add_status_note(f"{board}'s copies share its cut, so it no longer follows {cutters[0]}{more}")
        return list(dict.fromkeys(changed))

    def _now_shared(self, link):
        """The board, if this cut is a step of its own and it has since been copied: one cut in all the copies can't be
        where the cutter is for each. (A trim made inside a component is between two shared boards, and stays live.)"""
        step = next((o for o in link.InList if o.TypeId == "PartDesign::Boolean"), None)
        body = step.getParentGeoFeatureGroup() if step is not None else None
        if body is None or getattr(body, "SSRole", "") in OWN or hasattr(link, "SSTrimShared"):
            return None
        return next((self.bodies()[b] for b in trimmed_ids(link) if b in self.bodies()), body)

    def _trim_frame(self, link):
        """The place a trim's cutter is measured from: the board whose step it is, or the copy, row or mirrored side it
        is on top of. None in a shared board: there it stays as it stands to that board."""
        step = next((o for o in link.InList if o.TypeId == "PartDesign::Boolean"), None)
        if step is not None:
            body = step.getParentGeoFeatureGroup()
            return world_place(body) if body is not None and getattr(body, "SSRole", "") in OWN else None
        frame = self._trim_scope_frame(link)
        return world_place(frame) if frame is not None else None

    def _trim_scope_frame(self, link):
        cut = next((o for o in link.InListRecursive if o.TypeId == "Part::Cut"
                    and getattr(o, "SSOutsideScope", None) is not None), None)
        return self._outside_frame(cut.SSOutsideScope) if cut is not None else None

    def reseat_riders(self):
        """A piece drawn on a face of a trimmed board rides that face by FreeCAD's name for it, and a new cut can rename
        it. The piece goes back on the face in the same plane, or, if that was cut away, lets go and says so."""
        moved = []
        for bid, piece in self.bodies().items():
            support = getattr(piece, "AttachmentSupport", None)
            if not support or getattr(piece, "MapMode", "") != "FlatFace" or not support[0][1][0].startswith("?"):
                continue
            board = support[0][0]
            shared = self.definition(board) if getattr(board, "BodyId", "") else None
            if not any(o.TypeId == "PartDesign::Boolean" for o in getattr(shared, "Group", ())):
                continue
            pose = piece.getGlobalPlacement()
            seat = pose.multiply(piece.AttachmentOffset.inverse())
            up, shape, found = seat.Rotation.multVec(App.Vector(0, 0, 1)), self.world_shape(piece), []
            for i, face in enumerate(self._native_world_shape(board).Faces, 1):
                if isinstance(face.Surface, Part.Plane) and face.normalAt(0, 0).dot(up) > NORMAL_TOL \
                        and abs((face.CenterOfMass - seat.Base).dot(up)) < TOL:
                    found.append((face.distToShape(shape)[0], i))
            if found:
                piece.AttachmentSupport = [(board, f"Face{min(found)[1]}")]
                self.doc.recompute()
                here = piece.getGlobalPlacement()
                piece.AttachmentOffset = piece.AttachmentOffset.multiply(here.inverse()).multiply(pose)
            else:
                parent = pose.multiply(piece.Placement.inverse())
                piece.MapMode, piece.AttachmentSupport = "Deactivated", []
                if getattr(piece, "SSAttachTie", ""):
                    piece.SSAttachTie = ""
                piece.Placement = parent.inverse().multiply(pose)
                self.add_status_note(f"{piece.Label} let go of {board.Label}: the face it stood on was cut away")
            moved.append(bid)
        if moved:
            self.doc.recompute()
        return moved

    # ---------- a copy of a trimmed board ----------
    def trimmed_image_as_board(self, op_id, image):
        """A trimmed mirrored copy whose original is gone, about to be copied: a board of its own with the same features,
        mirrored, so that it and its copies are linked. (Before H784 trimming it had made it one; William's door does this.)"""
        bid = image.BodyId
        if not self.board(image).is_mirror or any(self.definition(o) is self.definition(image)
                                                  for b, o in self.bodies().items() if b != bid):
            return image
        cuts, trims = self.outside_features(image), trim_links(self.doc)
        links = [link for link in trims if any(cut in link.InListRecursive for cut in cuts)]
        by = list(dict.fromkeys(link.SSTrimBy for link in links))
        own = [link for link in trims if any(o in self.definition(image).Group for o in link.InList)]
        if not (links or own) or not all(self._is_trim(f) for f in cuts) or any(b not in self.bodies() for b in by):
            return image
        ref = self.board(image)
        group = self.assembly_of(image)
        self._mirrored_board(ref, group)
        if group is not None and not getattr(group, "SSKind", "") and len(self.assembly_members(group)) == 1:
            self.op_ungroup({"targets": [bid]})          # the pair's group: the copy would join it, and they'd move as one
        self._drop_trims_of_nothing([cut.Name for cut in cuts if self.doc.getObject(cut.Name) is not None])
        self.doc.recompute()
        if by:
            self.trim_boards({"id": op_id, "targets": [*by, bid], "cutters": len(by)})
        self.add_status_note(f"{self.body(bid).Label} is now a board of its own: what it mirrored is gone")
        return self.body(bid)

    @contextmanager
    def copies_keep_trims(self, op):
        """Around an action: a copy, or a mirrored copy, of a board whose trim is a cut on top of it (a rail of a row
        trimmed whole) would come out whole, since the cut isn't in the board it shares. It gets the same cut, in the
        shape it had: like any copy of a trimmed board, it doesn't follow the cutter."""
        names = [t for t in op.get("targets", []) if isinstance(t, str)] if op["type"] in ("move", "mirror", "rotate") else []
        before, trimmed = self.bodies() if names else {}, {}
        for bid in names:
            for member in ([bid] if bid in before else [o.BodyId for o in self.assembly_leaf_members(self.assemblies()[bid])]
                           if bid in self.assemblies() else []):
                board = before.get(member)
                if board is not None and (lost := self._trimmed_off(board)) is not None:
                    trimmed[member] = (*lost, *self._stands(board), board.Label)
        known = set(before)
        yield
        if not trimmed:
            return
        self.doc.recompute()
        made = [b for b in self.bodies() if b not in known]
        order = list(op.get("new_ids", []))
        for bid in made:
            board = self.body(bid)
            definition, place = self._stands(board)
            alike = [t for t in trimmed if trimmed[t][2] is definition]
            if not alike:
                continue
            per = max(len(order) // max(len(names), 1), 1)
            named = names[min(order.index(bid) // per, len(names) - 1)] if bid in order else None
            lost, label, _, was, _ = trimmed[named if named in alike else alike[0]]
            shape = lost.copy()
            shape.transformShape(place.multiply(was.inverse()), True)
            if self._solid_overlap(shape, self.world_shape(board)):
                self._trim_keep_shape(op, board, shape, label)

    def _stands(self, board):
        """(the shared Body or link a board repeats, the matrix that stands it in the world, reflections and all)."""
        mirrors, _ = mirror_chain(board) if getattr(board, "TypeId", "") == "Part::Mirroring" else ([], None)
        definition, place = self.board(board).placed_definition
        matrix = place.toMatrix() if place is not None else App.Matrix()
        from flip import reflection
        for mirror in reversed(mirrors):
            matrix = reflection(*mirror_plane_of(mirror)) * matrix
        return definition, matrix

    def _trimmed_off(self, board):
        """(what the trims on top of `board` took off it, in the world, the last one's name), or None."""
        scope = self.outside_scope(board)
        cuts = [f for f in self.outside_features(scope) if self._is_trim(f)] if scope is not None else []
        if not cuts:
            return None
        whole = self.board(board).upstream_shape()
        tools = [self._native_world_shape(cut.Tool) for cut in cuts]
        lost = whole.common(tools[0] if len(tools) == 1 else Part.makeCompound(tools))
        return (lost, cuts[-1].Label) if lost.Volume > TOO_SMALL else None

    @staticmethod
    def _is_trim(cut):
        """A cut on top made with other boards, not a drawn one (an extrusion) or a hole."""
        if cut.TypeId != "Part::Cut" or cut.Tool is None:
            return False
        tools = cut.Tool.Links if cut.Tool.TypeId == "Part::Compound" else [cut.Tool]
        return all(getattr(t, "SSRole", "") in ("solid-support", "cutter-kept") for t in tools)

    def _trim_keep_shape(self, op, board, shape, label):
        """Cut `shape` (world) out of `board` for good: a cut on top of a copy, a step in a board of its own."""
        scope = self.outside_scope(board)
        if scope is None or self.board(board).is_body:
            return self._trim_kept_step(op, board, shape, label)
        frame = self._outside_frame(scope)
        base = self._outside_input(scope, frame)
        kept = self._kept_shape(shape, label, frame.getParentGeoFeatureGroup())
        self.follow_frame(kept, frame, App.Placement())
        made = self._trim_stack({"id": op["id"], "kind": "trim"}, scope, frame, base, [kept])
        set_label(made, label)
        self.doc.recompute()

    def _trim_kept_step(self, op, board, shape, label):
        grain = self.grain_local(board)
        cut = self._cut_step(op["id"], board, [self._kept_shape(self._in_body(board, shape), label)], label)
        board.SSGrain = grain
        self.doc.recompute()
        return cut

    # ---------- letting go of the cutter ----------
    def keep_trim(self, link):
        """A trim stops following its cutter (Untie, a copy, the switch off): the cutter's shape now, as a plain solid."""
        steps = [o for o in link.InList if o.TypeId == "PartDesign::Boolean"]
        name = link.Label.removesuffix(" (cutter)")
        kept = self._kept_shape(Part.getShape(link).copy(), name, None if steps else link.getParentGeoFeatureGroup())
        if steps:
            for step in steps:
                step.setObjects([kept if o is link else o for o in step.Group])
        else:
            if (frame := self._trim_scope_frame(link)) is not None:
                self.follow_frame(kept, frame, kept.Placement)
            for user in list(link.InList):
                if user.TypeId == "Part::Compound":
                    user.Links = [kept if o is link else o for o in user.Links]
                elif user.TypeId == "Part::Cut":
                    user.Tool = kept
        self.drop_cutters([link])
        return kept

    def drop_cutters(self, tools):
        """Take a trim's cutters nothing reads any more out of the document."""
        self.drop_unread([t for t in tools if not t.InList and getattr(t, "SSRole", "") in SUPPORT])

    def drop_unread(self, gone):
        """Remove these and every support object only they read (a row copy's stand-in); never a board."""
        doomed, frontier = {o.Name for o in gone}, list(gone)
        while frontier:
            for o in frontier.pop().OutList:
                if o.Name not in doomed and getattr(o, "SSRole", "") in SUPPORT and all(d.Name in doomed for d in o.InList):
                    doomed.add(o.Name)
                    frontier.append(o)
        while doomed:                       # what others depend on first, its dependents after (deletion.remove_unneeded)
            ready = [n for n in doomed if not any(d.Name in doomed for d in self.doc.getObject(n).OutList)]
            for name in ready or list(doomed):
                self.doc.removeObject(name)
                doomed.discard(name)

    def keep_trims_of(self, oid):
        """`trim_follows_cutter` off: every cut this action made keeps its cutter's shape."""
        for link in trim_links(self.doc):
            if any(getattr(o, "SSOp", "") == oid for o in link.InListRecursive if o.TypeId in ("PartDesign::Boolean", "Part::Cut")):
                self.keep_trim(link)

    # ---------- the ties the window shows ----------
    def trim_ties(self):
        """Each cut that follows its cutter, in the window's tie shape (`live_ties`, I125)."""
        bodies, out, boxes = self.bodies(), [], {}

        def box_of(board):
            if board.BodyId not in boxes:
                boxes[board.BodyId] = self.world_shape(board).BoundBox
            return boxes[board.BodyId]

        for link in trim_links(self.doc):
            cutter = bodies.get(link.SSTrimBy) if not hasattr(link, "SSTrimShared") else None
            for bid in trimmed_ids(link) if cutter is not None else []:
                if bid not in bodies:
                    continue
                a, b = box_of(cutter), box_of(bodies[bid])
                box = a.intersected(b) if a.intersect(b) else b
                at = [round(c, 3) for c in box.Center]
                face = {"point": at, "normal": [0.0, 0.0, 1.0]}
                out.append({"id": f"trim:{bid}:{link.Name}", "kind": "trim", "how": "trim_follows_cutter", "board": bid,
                            "label": cutter.Label, **face, "target_board": cutter.BodyId, "target_face": face})
        return out

    def untie_trims(self, bid, which=""):
        """Untie on a trimmed board: its cuts (or the one named) keep the shape they have. Whether any did."""
        links = [link for link in trim_links(self.doc)
                 if bid in trimmed_ids(link) and which in ("", f"trim:{bid}:{link.Name}")]
        for link in links:
            self.keep_trim(link)
        return bool(links)

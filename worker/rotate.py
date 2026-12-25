"""Rotate (T297, H370): turn boards and drawings about an axis through a point, SketchUp's protractor.

`rotate` turns each target's own Placement about the line through `centre` along `axis` by `angle` degrees,
counter-clockwise when the axis points at you (the right-hand rule), in the op's one undo transaction (A22).
Nothing new is stored but the Placement (G02): a Body keeps its feature stack and body-local sketches, a Link
turns alone and still follows its definition, and a drawing's sketch turns with its outline (probe:
probes/H358-four-features/t297_rotate.py). Targets are Move's: boards, drawings, assemblies (each leaf member
turns, its offset in the assembly following) and rows. A row member turns its whole row (its host: the Body of a
native LinearPattern, the Draft array object) unless `detach`, which takes the station out first, as Move does
inside an entered row (I32), or `each`, which turns every copy in its own place by the same amount. `copy` makes
one linked copy first, Move's copy by zero (A22c: a plain board becomes a component), and turns the copy.

A live fit follows a turn of its board or its target (G04): refit reaches the target face at its new angle, a
valid solid (probes/H370-rotate-fit). A mirror turns its
plane when its original turns too (`board_turns`); alone, its original turns the mirrored way, as Move moves it (A11b).
Refused, saying why, and leaving nothing behind (G10): a turn after which a fit could no longer reach its face (it would pause:
`fit_partner`). A repeated group is one array (assembly.py `repeatable`) and turns as any row."""
from common import OpError, TOL, V, unit, vec
import FreeCAD as App
from board_kinds import is_row, mirror_plane_of, mirror_source_of, row_answers, row_host

CONTRACTS = [{
    "type": "rotate",
    "fields": {
        "targets": {"required": True, "kind": "[string]"},
        "centre": {"required": True, "kind": "Point", "description": "A point on the axis, world mm."},
        "axis": {"required": True, "kind": "Direction",
                 "description": "The axis; the angle turns counter-clockwise when it points at you."},
        "angle": {"required": True, "kind": "number", "unit": "angle", "description": "Degrees."},
        "copy": {"required": False, "kind": "bool", "default": False},
        "count": {"required": False, "kind": "int-convertible", "unit": "number", "default": 1},
        "divide": {"required": False, "kind": "bool", "default": False},
        "new_ids": {"required": False, "kind": "[string]"},
        "groups": {"required": False, "kind": "AssemblyCopyIds"},
        "detach": {"required": False, "kind": "bool", "default": False},
        "each": {"required": False, "kind": "bool",
                 "description": "Inside a row. True: every copy turns in its own place, as the picked one does. "
                                "False: the picked copy leaves the row and turns alone, the first one too."},
    },
    "refers_to": ["targets"],
    "creates": ["id", "new_ids", "groups.*"],
    "tool": "viewport/tools/rotate_tool.gd",
    "ensures": ["rotate.check_turned"],
}]


def turn_placement(centre, axis, angle):
    """The world placement that turns about the line through centre along axis by angle degrees."""
    return rotation_about(centre, App.Rotation(axis, angle))


def rotation_about(centre, rotation):
    """A world rotation whose centre stays fixed."""
    return App.Placement(centre - rotation.multVec(centre), rotation)


class RotateActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    def op_rotate(self, op):
        centre, axis, angle = vec(op["centre"]), unit(vec(op["axis"])), float(op["angle"])
        each = op.get("each")               # a copy made inside a row is on every copy whatever this says
        boards = self.bodies()
        drawings = [t for t in dict.fromkeys(op["targets"]) if t not in boards and t not in self.assemblies()
                    and self.drawing(t) is not None]
        if op.get("copy", False):
            if drawings:
                raise OpError("Drawings can be turned. Copy requires boards.", about=drawings)
            count = int(op.get("count", 1))
            divide = bool(op.get("divide", False))
            if count > 1 or divide:
                return self._rotate_polar_copies(op, centre, axis, angle, count, divide)
            inside = self.copy_in_row(op, [turn_placement(centre, axis, angle)])
            if inside:                               # A73: inside a row, a copy is on every copy (H675)
                return inside
            new_ids = list(op.get("new_ids", []))
            moved = {k: v for k, v in op.items() if k not in ("centre", "axis", "angle", "detach", "count", "divide")}
            self.op_move({**moved, "type": "move", "vector": [0, 0, 0], "count": 1, "divide": False})
            boards = self.bodies()
            made = new_ids or [f"{t}_2" for t in op["targets"]]
            return self.turn_boards([b for b in made if b in boards], centre, axis, angle, detach=False) + made
        sketches = [self.editable_drawing(t) for t in drawings]
        board_targets = [t for t in op["targets"] if t not in drawings]
        if each is False:         # one alone, whichever copy it is: it leaves the row, the first one too
            for t in board_targets:
                if t in self.bodies() and (self.board(self.body(t)).is_station or self.row_slot(self.body(t)) is not None):
                    self.op_detach({"targets": [t]}, first=True)
        turned = (self.turn_every_copy(board_targets, turn_placement(centre, axis, angle)) if each else
                  self.turn_boards(board_targets, centre, axis, angle, detach=op.get("detach", False)))
        if sketches:
            self.turn_drawings(sketches, turned, turn_placement(centre, axis, angle))
        return list(dict.fromkeys(drawings + turned))

    def _rotate_polar_copies(self, op, centre, axis, angle, count, divide):
        """Make polar copies of boards or components (PartDesign::PolarPattern or Draft PolarArray)."""
        n_total, _, _ = self._polar_counts(angle, count, divide)
        n_copies = max(n_total - 1, 1)
        new_ids = list(op.get("new_ids", []))
        groups = op.get("groups", {})
        destinations = set()
        for home, ids in groups.items():
            ids_list = ids if isinstance(ids, list) else [ids]
            if len(ids_list) != n_copies or len(set(ids_list)) != n_copies or destinations.intersection(ids_list):
                raise OpError("each copied assembly needs its own assembly id")
            destinations.update(ids_list)
        angles = ([angle * i / count for i in range(1, count)]
                  if (divide and abs(abs(angle) - 360.0) < 1e-6 and count > 1)
                  else [angle * i / count if divide else angle * i for i in range(1, count + 1)])
        inside = self.copy_in_row(op, [turn_placement(centre, axis, a) for a in angles])
        if inside:                                   # A73: inside a row, each polar copy is on every copy
            return inside
        changed = []
        handled = set()
        for comp, comp_targets in self.repeated_groups(groups, op["targets"]):
            _, comp_changed = self._make_draft_component_polar_row(
                comp, comp_targets, centre, axis, angle, count, divide, op["id"], new_ids, groups)
            changed += comp_changed
            handled.update(comp_targets)
        remaining = [t for t in op["targets"] if t not in handled]
        fallback = []
        for t in remaining:
            obj = self.body(t)
            if op.get("detach") and self.row_slot(obj) is not None:
                self.op_detach({"targets": [t]})
                obj = self.body(t)
            home = getattr(self.assembly_of(obj), "AssemblyId", "")
            ref = self.board(obj)
            if home not in groups and ref.is_body and self.row_slot(obj) is None and not self.arrays_of(obj):
                pp, row_changed = self._make_polar_pattern_row(
                    obj, centre, axis, angle, count, divide, op["id"], new_ids)
                if pp is None:
                    _, row_changed = self._make_draft_polar_row(
                        obj, centre, axis, angle, count, divide, op["id"], new_ids)
                changed += row_changed
                continue
            if home not in groups and ref.is_link and self.row_slot(obj) is None and not self.arrays_of(obj):
                _, row_changed = self._make_draft_polar_row(
                    obj, centre, axis, angle, count, divide, op["id"], new_ids)
                changed += row_changed
                continue
            fallback.append(t)
        if fallback:
            # Assembly copies or nested-row copies: copy once per polar angle and turn each copy set.
            per_target = [[new_ids.pop(0) if new_ids else f"{t}_{k + 2}" for k in range(len(angles))] for t in fallback]
            for k, ang in enumerate(angles):
                step_ids = [per_target[idx][k] for idx in range(len(fallback))]
                step_groups = {home: (ids[k] if isinstance(ids, list) else ids) for home, ids in groups.items()
                               if home in {getattr(self.assembly_of(self.body(t)), "AssemblyId", "") for t in fallback}}
                moved_op = {"id": f"{op['id']}_{k}", "type": "move", "targets": fallback,
                            "vector": [0, 0, 0], "copy": True, "count": 1, "divide": False,
                            "new_ids": step_ids, **({"groups": step_groups} if step_groups else {})}
                self.op_move(moved_op)
                self.turn_boards(step_ids, centre, axis, ang, detach=False)
                changed.extend(step_ids)
        return list(dict.fromkeys(changed))

    def turn_drawings(self, sketches, turned_boards, turn):
        """A drawing's sketch turns; it keeps its board only if that board turned too or it still lies on its face."""
        self.forget_drawing_outlines(sketches)
        for obj in sketches:
            obj.Placement = turn.multiply(obj.Placement)
        self.doc.recompute()
        boards = self.bodies()
        for obj in sketches:
            owner = getattr(obj, "OnBody", "")
            if not owner or owner in turned_boards or owner not in boards:
                continue
            correction = self.drawing_face_offset(obj, self.world_shape(boards[owner]), V())
            if correction is None:
                obj.OnBody = ""
            elif correction.Length > 0:
                obj.Placement = App.Placement(obj.Placement.Base + correction, obj.Placement.Rotation)

    def rotation_holders(self, targets, detach):
        """The objects whose Placement turns, by name (each once), and the boards that turn with them."""
        holders, moved = {}, []
        def add(obj, bids):
            if obj is not None and obj.Name in holders:
                return
            if obj is not None:
                holders[obj.Name] = obj
            moved.extend(bids)
        for t in dict.fromkeys(targets):
            if t in self.assemblies():
                for member in self.assembly_leaf_members(self.assemblies()[t]):
                    self.rotation_holders_of(member, detach, add)
                continue
            self.rotation_holders_of(self.body(t), detach, add)
        return list(holders.values()), list(dict.fromkeys(moved))

    def rotation_holders_of(self, obj, detach, add):
        bid = obj.BodyId
        if self.board(obj).is_mirror:
            add(obj, [bid])                  # apply_board_turn: its plane turns with it, or its original for it
            return
        if getattr(obj, "SSOutsideScope", None) is not None:
            add(None, [bid])                 # an outside piece of a row stays in the row frame, as with Move
            return
        if detach and self.shapes_repeated_group(obj):
            add(obj.LinkedObject, self.copies_of_part(obj))
            return
        if detach and self.row_slot(obj) is not None:
            self.op_detach({"targets": [bid]})
            obj = self.body(bid)
        rows = self.arrays_of(obj)
        if not rows:
            add(obj, [bid])
            return
        for arr in rows:
            members = [o.BodyId for o in self.row_members(arr)]
            add(row_host(arr), [arr.SSSource] + members)
            for o in self.row_members(arr):          # a copy made unique stands beside the row, following its slot
                if not self.board(o).is_station:
                    add(o, [])

    def turn_boards(self, targets, centre, axis, angle, detach=False):
        return self.apply_board_turn(targets, turn_placement(centre, axis, angle), detach)

    def turn_every_copy(self, targets, turn):
        """Turn the picked boards of a row in place, and every other copy of them the same way about the same spot on
        itself: the part the row repeats turns once (`_into_row_part`), and a copy made unique turns beside its slot."""
        turns, rows, moved, alone = {}, {}, [], []
        for t in dict.fromkeys(targets):
            board = self.body(t)
            slot = board.arr if self.board(board).is_station else self.row_slot(board)
            into = next(filter(None, (self._into_row_part(m) for m in self.draft_row_members(slot))), None) if slot else None
            if into is None:
                raise OpError(f"'{t}' isn't in a row whose copies can turn in place", about=[t])
            arr = into[0]
            if "parts" not in self.draft_entries(arr)[0]:       # a row of one board: that board is its one part
                self._set_draft_entries(arr, [{**e, "parts": [{
                    "id": e["id"], "body_name": into[2].Name, "label": e.get("label", ""),
                    "hidden": bool(e.get("hidden", False)), "pulled_from": ""}]} for e in self.draft_entries(arr)])
            self.doc.recompute()            # a row just converted: the station of a copy made unique stands at 0 till now
            slots = [(self.row_station(arr, e), e) for e in self.draft_entries(arr) if not e.get("deleted")]
            station, part = next((at, p["body_name"]) for at, e in slots for p in e["parts"] if p["id"] == t)
            if part in turns:
                continue                    # another copy of a board already turned
            own = rows.setdefault(arr.Name, station.inverse().multiply(turn).multiply(station))
            body = self.doc.getObject(part)
            turns[part] = (body, own)
            original = mirror_source_of(body).Name if self.board(body).is_mirror else ""    # turns the mirrored way
            for at, e in slots:
                for p in e["parts"]:
                    if p.get("deleted") or p["body_name"] not in (part, original):
                        continue
                    moved.append(p["id"])
                    if e.get("external") and p["body_name"] == part:
                        alone.append((p["id"], at.multiply(own).multiply(at.inverse())))
        self.apply_turns(*self.turns_with_mirrors(turns.values(), moved))
        for bid, own in alone:
            self.apply_turns([(self.body(bid), own)], [bid])
        return list(dict.fromkeys(moved))

    def row_station(self, arr, entry):
        """Where a row places what it repeats for `entry`'s copy, in the world (a copy made unique has one too)."""
        slot = next((i for i, e in self.draft_active_slots(arr) if e["id"] == entry["id"]), int(entry.get("index", 0)))
        return row_host(arr).Placement.multiply(self.draft_slot_local_placement(arr, slot, entry))

    def copy_station(self, board):
        """[position, quaternion, part] of the copy of a row `board` is in, so the window can draw a turn on every copy;
        `part` says which board of a repeated group it is. [] for a board in no row."""
        ref = self.board(board)
        if ref.is_station:
            arr, entry, part = board.arr, board._entry, (board._part or {}).get("body_name", "")
            at = row_host(arr).Placement.multiply(self.draft_slot_local_placement(arr, board.slot_idx, entry))
        elif (arr := self.row_slot(board)) is not None and not ref.is_mirror:
            entry, part = next(((e, p) for e in self.draft_entries(arr) for p in e.get("parts", [e])
                                if p.get("id") == board.BodyId), (None, None))
            if entry is None:
                return []
            at = board.Placement if row_answers(arr).on_host else self.row_station(arr, entry)
            part = part.get("body_name", "")
        else:
            return []
        return [[round(c, 6) for c in at.Base], [round(c, 9) for c in at.Rotation.Q], part]

    def board_turns(self, targets, turn, detach):
        """(what turns and by which turn, the boards that turn with it). A mirror whose original turns too turns its
        plane. Alone, it stays its original's mirror: the original turns the mirrored way, as Move moves it (A11b)."""
        holders, moved = self.rotation_holders(targets, detach)
        return self.turns_with_mirrors([(obj, self.turn_in_group(obj, turn)) for obj in holders], moved)

    def turns_with_mirrors(self, queue, moved):
        """[(object, its turn)] with the turns that mirrors among them ask of their originals."""
        turns, queue = {}, list(queue)
        names = {obj.Name for obj, _ in queue}
        for obj, own in queue:
            if self.board(obj).is_mirror:
                source = mirror_source_of(obj)
                if self.row_slot(obj) is None and source.Name not in names and getattr(source, "SSMirrorOf", None) not in moved:
                    if getattr(source, "SSMirrorOf", ""):
                        raise OpError(f"'{obj.BodyId}' mirrors a board in a row: turn the two together", about=[obj.BodyId])
                    plane = App.Matrix()
                    base, normal = mirror_plane_of(obj)
                    plane.move(base * -1)
                    flip = App.Matrix(*[(1.0 if i == j else 0.0) - 2 * normal[i] * normal[j] if i < 3 and j < 3
                                        else float(i == j) for i in range(4) for j in range(4)])
                    back = App.Matrix()
                    back.move(base)
                    plane = back.multiply(flip).multiply(plane)
                    others = {}
                    if getattr(source, "SSRole", "") == "component-part":      # a pair a row repeats: just its original
                        queue.append((source, App.Placement(plane.multiply(own.toMatrix()).multiply(plane))))
                        continue
                    self.rotation_holders_of(source, False, lambda o, bids: (others.update({o.Name: o}) if o else None,
                                                                             moved.extend(b for b in bids if b)))
                    queue += [(o, App.Placement(plane.multiply(own.toMatrix()).multiply(plane))) for o in others.values()]
                    continue
            if obj.Name in turns and not turns[obj.Name][1].isSame(own, 1e-9):
                raise OpError("two mirrors of one board would turn it two ways: turn them with their original",
                              about=[getattr(obj, "BodyId", "")])
            turns[obj.Name] = (obj, own)
        return list(turns.values()), list(dict.fromkeys(moved))

    @staticmethod
    def turn_in_group(obj, turn):
        """A world turn of the first copy, as a part of the group its row repeats makes it (every other object: as is)."""
        if getattr(obj, "SSRole", "") != "component-part":
            return turn
        part = obj.getParentGeoFeatureGroup()
        while (outer := part.getParentGeoFeatureGroup()) is not None:      # a group inside the repeated one
            part = outer
        frame = next(o for o in part.InList if is_row(o)).Placement
        return frame.inverse().multiply(turn).multiply(frame)

    def turn_mirror_plane(self, mirror, turn):
        """Turn a mirror's plane; returns where its Base belongs, in its own container."""
        base, normal = mirror_plane_of(mirror)
        inward = self.board(mirror).parent_placement.inverse()
        mirror.Normal = inward.Rotation.multVec(turn.Rotation.multVec(normal))
        return inward.multVec(turn.multVec(base))

    def apply_board_turn(self, targets, turn, detach=False):
        """Apply a world turn with Rotate's holder and live-fit rules."""
        if not targets:
            return []
        return self.apply_turns(*self.board_turns(targets, turn, detach))

    def apply_turns(self, turns, moved):
        """Turn each object by its own turn ([(object, turn)]); `moved` are the boards that turn with them."""
        holders = [obj for obj, _ in turns]
        touched = self.fits_touched(moved)
        rebase, followers = {}, []
        moving_names = {obj.Name for obj in holders}
        for obj, turn in turns:
            if self.move_attached_piece(obj, turn, moving_names):
                continue
            group = self.assembly_of(obj)
            pose = self.assembly_pose(group) if group is not None else None
            if self.board(obj).is_mirror:
                there = self.turn_mirror_plane(obj, turn)
                self.shift_group_member(obj, "Base", there - obj.Base, pose)
                if pose is not None and getattr(group, "SSAnchor", "") in moved:
                    rebase[group.Name] = group
                continue
            before = App.Placement(obj.Placement)
            after = turn.multiply(before)
            if (row := self.row_slot(obj)) is not None:
                for c in "xyz":
                    obj.setExpression(f"Placement.Base.{c}", None)
                obj.Placement = after
                followers.append((obj, row))
                continue
            obj.Placement = App.Placement(before.Base, after.Rotation)
            self.shift_group_member(obj, "Placement.Base", after.Base - before.Base, pose)
            if pose is not None and getattr(group, "SSAnchor", "") in moved:
                rebase[group.Name] = group
        if followers:
            self.doc.recompute()
        for obj, row in followers:
            self.follow_row_slot(obj, row, obj.SSArrayIndex, nudge=obj.SSArrayNudge)
        if rebase:
            self.doc.recompute()
            for group in rebase.values():
                if not self.assembly_pose(group).ExpressionEngine:
                    self.place_assembly(group)
        self.fit_partner(touched, moved)
        return moved

    def fits_touched(self, moved):
        """Live fits whose fitted board or target turns without the other, with their pre-turn face reference."""
        import plane_fit
        bodies, moved = self.bodies(), set(moved)
        touched = [(tip, src) for tip, _, src, _ in plane_fit._active_tips(self, bodies, promote=False)
                   if (getattr(src, "BodyId", "") in moved) != (tip.SSTargetId in moved)]
        if not touched:
            return []
        refs = plane_fit.refit_inputs(self)
        return [(tip, src, refs.get(tip.Name, (None, None))[1]) for tip, src in touched]

    def fit_partner(self, touched, moved):
        """Refuse a turn after which a live fit could no longer meet its target (G10, probes/H370-rotate-fit).

        A fit and its target turned together stay as they are (both placements turn rigidly). One turned alone:
        refit follows it (G04), reaching the target's face at its new angle, which stays a valid solid; but when the
        face is no longer ahead of the fitted end (a quarter turn of the fitted board, say) refit would pause or
        detach the fit and leave the board short of its target. That turn is refused, naming both boards. Asked after
        the turn, with the same face reference refit itself uses (plane_fit.update)."""
        if not touched:
            return
        import plane_fit
        self.doc.recompute()
        bodies, moved = self.bodies(), set(moved)
        for tip, src, reference in touched:
            target = bodies.get(tip.SSTargetId)
            _, plane, state = plane_fit._resolve_face(self, target, tip, along=plane_fit._along_dir(src, tip),
                                                      reference=reference)
            if state != "live" or plane is None:
                fitted = src.BodyId
                turned, other = (fitted, tip.SSTargetId) if fitted in moved else (tip.SSTargetId, fitted)
                raise OpError(f"'{fitted}' is fitted to '{tip.SSTargetId}': after turning '{turned}' alone the fit "
                              f"can't reach that face and would pause. Turn both together, or detach the fit first",
                              about=[turned, other])


def check_turned(op, before, after):
    """Each turned board's world solid is its old one turned (copies: the source turned; the source unchanged)."""
    centre, axis, angle = vec(op["centre"]), unit(vec(op["axis"])), float(op["angle"])
    turn = turn_placement(centre, axis, angle)
    shapes = before["shapes"]
    failures = {}
    from move import _same_world_solid
    if op.get("copy"):
        count = int(op.get("count", 1))
        divide = bool(op.get("divide", False))
        if divide and abs(abs(angle) - 360.0) < 1e-6 and count > 1:
            angles = [angle * i / count for i in range(1, count)]
        elif divide:
            angles = [angle * i / count for i in range(1, count + 1)]
        else:
            angles = [angle * i for i in range(1, count + 1)]
        new_ids = list(op.get("new_ids", ()))
        n_copies = len(angles)
        for idx, source in enumerate(op["targets"]):
            if source not in shapes:
                continue
            passed, detail = _same_world_solid(shapes[source], after["shapes"].get(source))
            if not passed:
                failures[source] = "source changed: " + detail
            for k, ang in enumerate(angles):
                pos = idx * n_copies + k
                if pos >= len(new_ids):
                    break
                dest = new_ids[pos]
                expected = shapes[source].copy()
                expected.Placement = turn_placement(centre, axis, ang).multiply(expected.Placement)
                passed, detail = _same_world_solid(expected, after["shapes"].get(dest))
                if not passed:
                    failures[dest] = detail
        return not failures, failures
    # `each`: the first picked board turns as asked, another picked copy about its own spot
    picked = op["targets"][:1] if op.get("each") else op["targets"]
    targets = [bid for t in picked for bid in before["groups"].get(t, [t])]
    for bid in targets:
        if bid in before["fit_anchors"] and bid in after["fit_anchors"]:
            # A live fit reshapes its fitted end as it turns; the fixed end turns exactly.
            error = (after["fit_anchors"][bid] - turn.multVec(before["fit_anchors"][bid])).Length
            if error > TOL:
                failures[bid] = f"fixed end differs by {error:.6g} mm"
            continue
        if bid not in shapes or bid in before.get("framed", ()):     # a trim stays where its cutter is (move.py)
            continue
        expected = shapes[bid].copy()
        expected.Placement = turn.multiply(expected.Placement)
        passed, detail = _same_world_solid(expected, after["shapes"].get(bid))
        if not passed:
            failures[bid] = detail
    return not failures, failures

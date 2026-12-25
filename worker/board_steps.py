"""Board history, stage 2 (T323, H446): apply one later step on its own, on the board as it is shown now.

A board stepped back (H408's `set_board_tip`) keeps its later steps in the Body, grey. `board_apply_step` goes to step
`at` (where the board was shown when you right-clicked: the clicks before it are folded into it when you leave the
board, U06) and takes one later step and makes it again by replay (docs/proposals/T323-undo-tree.md, sections 2, 3 and 7): the op or ops that made
it, carried in the op itself (`ops`, copied by the window from its op list), run again with fresh IDs
(`<this op's id>.<n>`) at the board's Tip, so it lands as the next step after the shown one, and its faces and edges
are found again by geometry, where you drew them (A03, G08). The steps between are skipped and stay grey.

The original step leaves the Body in the same transaction: the chain stays the one a person would build (G14), and
going forward later can't make the same cut twice. The step is now a normal one; its old self stays in the journal
(the op that made it), so ⌘Z brings it back as it was.

Refused with the reason, leaving nothing (G10; the transaction is aborted): a face or edge the step used is gone (the
op's own refusal, named), or it changes nothing on the board as it is now (section 3's volume check: the clash case,
a cut that lands inside a hole already there)."""
import re

from board_kinds import is_folder, linear_row_of
from common import OpError, board_label
from feature_stack import predecessor
from naming import shape_chain, step_of

CONTRACTS = [{
    "type": "board_apply_step",
    "fields": {
        "body": {"kind": "nonempty string", "description": "The board, as Properties shows it."},
        "at": {"kind": "integer", "unit": "number", "description": "The step the board shows when it is applied: it goes there first."},
        "step": {"kind": "integer", "unit": "number", "description": "The later (grey) step, counted from 1 as Properties lists them."},
        "ops": {"kind": "[op]", "description": "The ops that made that step, as they are in the op list (old IDs)."},
        "prev_step": {"required": False, "kind": "integer", "unit": "number", "viewport_only": True},
    },
    "refers_to": ["body"],
    "creates": ["id"],
    "tool": "viewport/property_panel.gd",
}]

OWN_DRAWINGS = ("Sketcher::SketchObject", "PartDesign::SubShapeBinder", "PartDesign::Point", "Part::Plane")
DID_NOTHING = 1e-3      # mm³: a step that changes the board's volume by less than this did nothing (section 3)


def fresh_ops(op):
    """The step's ops with fresh IDs (U02): `<op id>.<n>`, and every reference to one of them (a push's drawing,
    `target.rect`) pointed at its new ID. Deterministic, so a rebuild or a reopen makes the same objects."""
    ids = {o["id"]: f"{op['id']}.{n}" for n, o in enumerate(op["ops"], 1)}

    def renamed(v):
        if isinstance(v, str):
            return ids.get(v, v)
        if isinstance(v, list):
            return [renamed(x) for x in v]
        if isinstance(v, dict):
            return {k: renamed(x) for k, x in v.items()}
        return v
    return [dict(renamed(o), id=ids[o["id"]]) for o in op["ops"]]


def _links_to(user, obj):
    """Whether `user` is made from `obj`, not just reads a value of it."""
    held = [getattr(user, p) for p in user.PropertiesList if user.getTypeIdOfProperty(p).startswith("App::PropertyLink")
            or user.getTypeIdOfProperty(p).startswith("App::PropertyXLink")]
    flat = lambda v: [x for i in v for x in flat(i)] if isinstance(v, (list, tuple)) else [v]
    return obj in flat(held)


class BoardStepsActions:
    def op_board_apply_step(self, op):
        """Apply just one later step of a stepped-back board (H446): see the module's docstring."""
        import op_contracts
        bid = op["body"]
        ref = self.board(self.body(bid))
        definition = ref.definition
        name = board_label(bid)
        if not ref.shown.steps_back or linear_row_of(definition) is not None:
            raise OpError(f"{name}'s shape comes from a row or a mirror: apply the step on the board it copies",
                          about=[bid])
        chain = shape_chain(definition)
        names = [f.Name for f in chain]
        tip = getattr(definition, "Tip", None)
        at, step = int(op["at"]), int(op["step"])
        if not 1 <= at < step <= len(chain):
            raise OpError(f"{name} has no step {step} later than step {at} to apply ({len(chain)} steps)", about=[bid])
        if tip is None or tip.Name != names[at - 1]:
            # The window folds the clicks before an Apply into it when you leave the board (U06): show `at` first.
            self.op_set_board_tip({"body": bid, "step": at})
        feat = chain[step - 1]
        what = f"Step {step} of {name}, {step_of(feat, step - 1)['label']}"
        made = [i for i in (getattr(feat, "SSOps", "") or getattr(feat, "SSOp", "")).split(",") if i]
        given = {o["id"] for o in op["ops"]}
        if not made or not set(made) <= given:
            raise OpError(f"{what}, wasn't made by the ops sent with it, so it can't be made again", about=[bid])

        before = self.world_shape(self.body(bid)).Volume
        self.remove_step(definition, feat)
        changed = [bid]
        for sub in fresh_ops(op):
            problem = op_contracts.validate(sub)
            try:
                if problem:
                    raise OpError(problem)
                changed += [b for b in getattr(self, "op_" + sub["type"])(op_contracts.coerce_integers(sub)) or []
                            if b not in changed]
                self.doc.recompute()
            except OpError as e:
                raise OpError(f"{what}, can't go on the board as it is now: {e}", about=[bid]) from e
        after = self.world_shape(self.body(bid)).Volume
        if abs(after - before) < DID_NOTHING:
            raise OpError(f"{what}, changes nothing on the board as it is now", about=[bid])
        return changed

    def remove_step(self, body, feat):
        """Take one shape step out of a Body: whatever was built on it is built on the step before it (edges and faces keep
        FreeCAD's names for now; `refind_rolled_back_dressups` and delete_step.py find them by geometry), a value read from it
        stays as a plain number, then its own drawings go, then it (what others depend on first, worker/AGENTS.md)."""
        base = predecessor(feat)
        tools = list(feat.Group) if feat.TypeId == "PartDesign::Boolean" else []
        own = self._step_drawings(body, feat)
        for user in dict.fromkeys(o for gone in (feat, *own) for o in gone.InList if o not in own and o != feat):
            self._read_no_more(user, {feat.Name, *(o.Name for o in own)})
            if user != body:
                self._build_on(user, feat, base)
        if body.Tip == feat:
            self.set_tip(body, base)
        for o in (*own, feat):                      # one removed with its formulas doesn't follow them again after Undo
            for path, _ in list(o.ExpressionEngine):
                o.setExpression(path, None)
        for name in [o.Name for o in (*own, feat)]:
            self.doc.removeObject(name)
        self.drop_cutters(tools)

    @staticmethod
    def _build_on(user, feat, base):
        """Every link from `user` to the step `feat` goes to `base`."""
        for prop in user.PropertiesList:
            kind = user.getTypeIdOfProperty(prop)
            if not kind.startswith("App::PropertyLink") or prop == "Group":
                continue
            value = getattr(user, prop)
            if kind == "App::PropertyLink" and value == feat:
                setattr(user, prop, base)
            elif kind == "App::PropertyLinkList" and feat in value:
                setattr(user, prop, [base if o == feat else o for o in value])
            elif kind == "App::PropertyLinkSub" and value and value[0] == feat:
                setattr(user, prop, (base, list(value[1])))
            elif kind == "App::PropertyLinkSubList" and prop != "ExternalGeometry" and any(o == feat for o, _ in value):
                setattr(user, prop, [(base if o == feat else o, subs) for o, subs in value])

    def _read_no_more(self, user, names):
        """A length or a place worked out from what is going (a cut down to a mortise's floor) keeps its last value."""
        reads = re.compile(r"(?<![\w.])(" + "|".join(map(re.escape, sorted(names))) + r")\.")
        for path, text in list(getattr(user, "ExpressionEngine", ())):
            if not reads.search(text):
                continue
            if path == "Length" and hasattr(user, "SSTiedTo"):
                self.break_length_link(user, user.Length.Value)
            else:
                user.setExpression(path, None)

    @staticmethod
    def _step_drawings(body, feat):
        """What only this step is made from (a value read from it doesn't count): its drawing, the point a tangent drawing
        touches at, a shared cut's link to its drawing. In the order they can be removed: what others depend on first."""
        own = [feat]
        for o in own:
            own += [c for c in dict.fromkeys(o.OutList) if c not in own and c.TypeId in OWN_DRAWINGS
                    and all(d in own or d == body or is_folder(d) or not _links_to(d, c) for d in c.InList)]
        return own[:0:-1]

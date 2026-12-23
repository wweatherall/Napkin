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
from board_kinds import linear_row_of
from common import OpError, board_label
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
        """Take one shape step out of a Body: what was built on it is built on the step before it (a dress-up's edges
        are found again by geometry afterwards, `refind_rolled_back_dressups`), then its own drawing goes, then it
        (what others depend on first, worker/AGENTS.md)."""
        base = getattr(feat, "BaseFeature", None)
        for o in list(body.Group):
            if o is feat:
                continue
            if getattr(o, "BaseFeature", None) is feat:
                o.BaseFeature = base
            link = getattr(o, "Base", None)
            if o.TypeId in ("PartDesign::Fillet", "PartDesign::Chamfer") and link and link[0] is feat:
                o.Base = (base, list(link[1]))
        if body.Tip is feat:
            self.set_tip(body, base)
        profile = getattr(feat, "Profile", None)
        sketch = profile[0] if profile else None
        tools = list(feat.Group) if feat.TypeId == "PartDesign::Boolean" else []
        if sketch is not None and not any(o is not feat and sketch in getattr(o, "OutList", []) for o in body.Group):
            self.doc.removeObject(sketch.Name)
        self.doc.removeObject(feat.Name)
        self.drop_cutters(tools)

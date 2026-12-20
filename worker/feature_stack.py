"""Native feature ancestry and insertion order (I110, A55, T312).

BoardRef owns instance geometry and placement. This module owns solid ancestry,
including the difference between a live Tip and the end of a saved history.
"""
from itertools import takewhile

from board_kinds import BoardRef, linear_row_of, row_kind, single_board_tip

BAKED = "Baked in"
DRESSUP_TYPES = ("PartDesign::Fillet", "PartDesign::Chamfer",
                 "PartDesign::SubtractivePipe", "PartDesign::AdditivePipe")
HOLE = "PartDesign::Hole"
KEPT_LAST = DRESSUP_TYPES + (HOLE,)


def predecessor(feature, *, mirrors=False):
    """Previous solid, excluding sketches and the retained stock of a native fit."""
    base = getattr(feature, "BaseFeature", None)
    if base is not None:
        return base
    if feature.TypeId == "Part::Mirroring":
        return single_tip(feature) if mirrors else None
    if feature.TypeId in DRESSUP_TYPES:
        link = getattr(feature, "Base", None) or getattr(feature, "Spine", None)
        return link[0] if link else None
    base = getattr(feature, "Base", None)
    if hasattr(base, "Name"):
        return base
    if feature.TypeId == "Part::MultiFuse" and feature.Shapes:
        return feature.Shapes[0]
    return None


def walk(tip, *, mirrors=False):
    """Tip to base, following solid links once each (also safe on incomplete documents)."""
    seen = set()
    while tip is not None and tip.Name not in seen:
        seen.add(tip.Name)
        yield tip
        tip = predecessor(tip, mirrors=mirrors)


def single_tip(board):
    return single_board_tip(BoardRef(None, board).definition)


def kind(feature):
    """Classify a solid step, independent of its label and geometric edge names."""
    if feature.TypeId in DRESSUP_TYPES:
        return "dress-up"
    if feature.TypeId == HOLE:
        return "hole"
    if feature.TypeId in ("Part::Mirroring", "PartDesign::Mirrored"):
        return "mirror"
    if feature.TypeId in ("PartDesign::LinearPattern", "PartDesign::PolarPattern", "PartDesign::MultiTransform"):
        return "pattern"
    return "base" if predecessor(feature) is None else "additive/subtractive"


def shape_chain(board):
    """Longest native history, including steps beyond Tip, excluding retained stock and sketches."""
    body = BoardRef(None, board).definition
    features = [f for f in getattr(body, "Group", ()) if f.isDerivedFrom("PartDesign::Feature")]
    members = set(features)
    bases = {predecessor(f) for f in features}
    best = []
    for end in features:
        if end not in bases:
            chain = list(takewhile(members.__contains__, walk(end)))
            if len(chain) >= len(best):
                best = chain
    return best[::-1]


def board_shape_chain(board):
    """The single board's history, even when its definition is repeated in a row."""
    body = BoardRef(None, board).definition
    row = linear_row_of(body)
    if row is None:
        return shape_chain(body)
    end = getattr(row, "SSHistoryEnd", None) or row.BaseFeature
    return list(takewhile(lambda f: f.isDerivedFrom("PartDesign::Feature"), walk(end)))[::-1]


def kept_last_stack(tip, *, stop_at=None, types=KEPT_LAST):
    stack = []
    for feature in walk(tip):
        if feature is stop_at or feature.TypeId not in types or getattr(feature, "Label2", "") == BAKED:
            break
        stack.append(feature)
    return predecessor(stack[-1]) if stack else tip, stack[::-1]


def active_pattern(body):
    row = linear_row_of(body)
    return row if row is not None and row in walk(body.Tip) else None


def insertion(body, feature_kind="additive/subtractive", *, pattern=None, outside=False):
    """(base, steps to replay) for an insertion into a Body's active feature stack.
    An inside row edit is in the source stack, an outside edit above the pattern.
    Baked steps mark the boundary of the trailing stack.
    """
    tip = pattern.BaseFeature if pattern is not None and not outside else body.Tip
    types = {"hole": (), "dress-up": (HOLE,)}.get(feature_kind, KEPT_LAST)
    return kept_last_stack(tip, stop_at=pattern if outside else None, types=types)


def insertion_for(ref, *, outside=False):
    """Insertion on a shared definition or native pattern; None for an instance's separate stack."""
    if outside and ref.outside_mode != "after_pattern":
        return None
    body, _, pattern = ref.feature_target(outside=outside)
    return body, pattern, *insertion(body, pattern=pattern, outside=outside)


def begin_source_edit(body):
    """Step under an active pattern, remembering the visible Tip (which may be above it)."""
    row = active_pattern(body)
    # Match BoardRef’s before_pattern policy for native linear stations.
    if row_kind(row) != "linear":
        row = None
    saved = body.Tip
    if row is not None:
        body.Tip = row.BaseFeature
    return row, saved


def finish_source_edit(model, body, site, feature=None):
    row, saved = site
    if row is not None or feature is not None:
        model.seat_feature(body, feature or body.Tip, row)
    if row is not None and saved is not row:
        model.set_tip(body, saved)

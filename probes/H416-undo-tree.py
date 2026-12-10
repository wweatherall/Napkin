"""H416 (T323) probe: a board's own undo tree. Builds a board from Napkin ops (rectangle, pull, a cut, a fillet, a
second cut), takes step 2 a different way, and re-applies the old steps 3 and later two ways:
  A. kept in the Body: FreeCAD's own rebuild (edit step 2 in place, or insert 2' at Tip and suppress the old 2);
  B. kept as Napkin ops in the journal and replayed through Session.sync (references found again by geometry).
Then merging (U03, William 2026-12-10): replay one branch's ops on top of the other as it is now, judge each op by
the volume it changes (the same as where it was made: landed; different: landed differently; failed: failed), and
take a bad result back two ways (sync back inside the live document, or a scratch copy). Findings:
docs/proposals/T323-undo-tree.md. Run: python3 tools/freecad_probe.py probes/H416-undo-tree.py"""
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "worker"))

import FreeCAD as App  # noqa: E402
from naming import shape_chain  # noqa: E402
from scenario.context import face  # noqa: E402
from session import Session  # noqa: E402


def say(*a):
    print(*a, flush=True)


def ms(t0):
    return round((time.perf_counter() - t0) * 1000, 1)


# ---------------- the board and its steps ----------------
TOP = [0, 0, 1]


def rect_on(rid, point, size):
    return dict(id=rid, type="rect", plane=dict(on=face("b1", TOP, point)), size=size)


def circle_on(cid, point, radius):
    return dict(id=cid, type="circle", plane=dict(on=face("b1", TOP, point)), radius=radius)


def cut(pid, rid, depth):
    return dict(id=pid, type="push_pull", target=dict(rect=rid), distance=-depth)


STEP1 = [dict(id="r1", type="rect", plane=dict(origin=[0, 0, 0], normal=[0, 0, 1]), size=[100, 60]),
         dict(id="nb1", type="new_board", target=dict(rect="r1"), distance=20, body="b1")]
STEP2 = [circle_on("c1", [30, 30, 20], 12), cut("p1", "c1", 10)]                       # a round cut
STEP3 = [dict(id="f1", type="fillet", radius=2.0, targets=[dict(body="b1", a=[0, 0, 20], b=[100, 0, 20])])]
STEP4 = [rect_on("r2", [75, 25, 20], [10, 10]), cut("p2", "r2", 5)]                    # a second, square cut
OLD = STEP1 + STEP2 + STEP3 + STEP4

# Step 2 taken a different way. Each keeps its own op IDs (U02: no reuse across branches).
VARIANTS = {
    "deeper (same cut, 15 deep)": [circle_on("c1d", [30, 30, 20], 12), cut("p1d", "c1d", 15)],
    "moved (cut at x 50)": [circle_on("c1m", [50, 30, 20], 12), cut("p1m", "c1m", 10)],
    "bigger (radius 16)": [circle_on("c1b", [30, 30, 20], 16), cut("p1b", "c1b", 10)],
    "notch (takes the filleted edge)": [rect_on("c1n", [0, 0, 20], [100, 8]), cut("p1n", "c1n", 5)],
    "clash (a hole where step 4 starts)": [circle_on("c1c", [78, 30, 20], 12), cut("p1c", "c1c", 10)],
}


def vol(s):
    b = s.model.body("b1")
    return round(b.Shape.Volume, 2) if b is not None and not b.Shape.isNull() else None


def chain_text(s):
    body = s.model.body("b1")
    out = []
    for f in body.Group:
        if not f.isDerivedFrom("PartDesign::Feature"):
            continue
        flags = []
        if getattr(f, "Suppressed", False):
            flags.append("suppressed")
        if body.Tip is not None and f.Name == body.Tip.Name:
            flags.append("Tip")
        if not f.isValid():
            flags.append("INVALID")
        base = getattr(f, "BaseFeature", None)
        out.append(f"{f.Label}<-{base.Label if base else '-'}{'[' + ','.join(flags) + ']' if flags else ''}")
    return " | ".join(out)


def statuses(s, ids):
    by = {e["op"].get("id"): e for e in s.applied}
    out = {}
    for i in ids:
        e = by.get(i)
        out[i] = "missing" if e is None else e["status"] + (f" ({e.get('message')})" if e.get("message") else "")
    return out


def point_in(s, p):
    return s.model.body("b1").Shape.isInside(App.Vector(*p), 0.001, True)


def fresh(tmp, name, ops):
    s = Session(str(Path(tmp) / f"{name}.FCStd"), fresh=True)
    t0 = time.perf_counter()
    s.sync(ops)
    return s, ms(t0)


# ---------------- 1. step 2 a different way, the old steps re-applied ----------------
def re_apply(tmp):
    say("\n######## 1. Take step 2 a different way, re-apply old steps 3-4 ########")
    s, t = fresh(tmp, "old", OLD)
    old_vol = vol(s)
    say(f"old future built in {t} ms: volume {old_vol}; statuses {statuses(s, [o['id'] for o in OLD])}")
    say(f"  chain: {chain_text(s)}")
    say(f"  front top edge rounded (point (50,0.2,19.8) outside)? {not point_in(s, [50, 0.2, 19.8])}")
    has_suppressed = hasattr(s.model.body("b1").Group[-1], "Suppressed")
    say(f"  PartDesign features have Suppressed: {has_suppressed}")
    s.close()

    rows = []
    for name, step2 in VARIANTS.items():
        say(f"\n--- variant: {name} ---")
        ids34 = [o["id"] for o in STEP3 + STEP4]
        # Truth: what the new branch would be if William had made it fresh (Napkin ops, refs by geometry).
        truth, t_truth = fresh(tmp, "truth", STEP1 + step2 + STEP3 + STEP4)
        truth_vol, truth_st = vol(truth), statuses(truth, ids34)
        truth_round = not point_in(truth, [50, 0.2, 19.8]) if truth_vol else None
        say(f"  B. journal replay (fresh build of 1, 2', 3, 4): {t_truth} ms, volume {truth_vol}, {truth_st}")
        truth.close()

        # B'. Journal replay inside the live document: sync from the old future to the new one (prefix kept,
        # FreeCAD undo takes 2-4 back, 2', 3, 4 applied).
        s, _ = fresh(tmp, "live", OLD)
        t0 = time.perf_counter()
        how, _ = s.sync(STEP1 + step2 + STEP3 + STEP4)
        t_sync = ms(t0)
        say(f"  B'. sync in the live document ({how}): {t_sync} ms, volume {vol(s)}")
        s.close()

        # A. Kept in the Body. A1 for the changed dimension: edit Pocket.Length in place, FreeCAD rebuilds.
        # A2 otherwise: step back to step 1 (H408's set_board_tip), insert 2' (FreeCAD rewires the old step 2 onto
        # it), suppress the old step 2, go forward to the end; FreeCAD rebuilds 3-4 with their own references.
        s, _ = fresh(tmp, "body", OLD)
        body = s.model.body("b1")
        chain = shape_chain(body)
        old2 = chain[1]
        t0 = time.perf_counter()
        if name.startswith("deeper"):
            old2.Length = 15.0
            s.doc.recompute()
            way = "A1 edit in place"
        else:
            s.sync(OLD + [dict(id="tipback", type="set_board_tip", body="b1", step=1, prev_step=4)] + step2)
            old2.Suppressed = True
            s.sync(OLD + [dict(id="tipback", type="set_board_tip", body="b1", step=1, prev_step=4)] + step2
                   + [dict(id="tipfwd", type="set_board_tip", body="b1", step=99, prev_step=2)])
            s.doc.recompute()
            way = "A2 insert + suppress"
        t_body = ms(t0)
        bvol = vol(s)
        valid = all(f.isValid() for f in shape_chain(body) if not getattr(f, "Suppressed", False))
        bround = not point_in(s, [50, 0.2, 19.8]) if bvol else None
        same = bvol is not None and truth_vol is not None and abs(bvol - truth_vol) < 0.05
        say(f"  {way}: {t_body} ms, volume {bvol} (journal replay {truth_vol}: {'SAME' if same else 'DIFFERENT'}), "
            f"all valid {valid}, front edge rounded {bround} (replay: {truth_round})")
        say(f"  chain: {chain_text(s)}")
        # Does the kept-in-the-Body file survive a save and reopen, and what does it look like?
        s.save()
        path = s.path if hasattr(s, "path") else None
        s.close()
        if path:
            t0 = time.perf_counter()
            s2 = Session(path)
            say(f"  reopened in Napkin in {ms(t0)} ms: volume {vol(s2)}, chain {chain_text(s2)}")
            s2.close()
        rows.append((name, way, t_body, bvol, valid, t_truth, t_sync, truth_vol, truth_st, same))

    say("\nSUMMARY 1 | variant | kept-in-Body way | ms | volume | valid | journal replay fresh ms | live sync ms | "
        "replay volume | replay statuses of 3,4 | same?")
    for r in rows:
        say("SUMMARY 1 | " + " | ".join(str(x) for x in r))


# ---------------- 2. merging: one branch's ops on top of the other as it is now ----------------
COMMON = STEP1 + STEP2
A_TAIL = STEP3 + STEP4 + [dict(id="pa", type="set_material", targets=["b1"], material="black-walnut")]
B_TAILS = {
    "independent cut": [circle_on("c3", [50, 48, 20], 6), cut("p3", "c3", 8)],
    "same edge, other radius": [dict(id="fb", type="fillet", radius=3.0,
                                     targets=[dict(body="b1", a=[0, 0, 20], b=[100, 0, 20])])],
    "moved board": [dict(id="mb", type="move", targets=["b1"], vector=[0, 100, 0])],
    "notch takes the edge": [rect_on("nb", [0, 0, 20], [100, 8]), cut("pnb", "nb", 5)],
    "painted cherry": [dict(id="pb", type="set_material", targets=["b1"], material="black-cherry")],
}


def op_effects(s_tmp, base_ops, tail):
    """Volume each op of `tail` changes when applied in order after `base_ops` (one sync per op)."""
    s = s_tmp
    s.sync(base_ops)
    out, ops = [], list(base_ops)
    for op in tail:
        before = vol(s)
        ops.append(op)
        s.sync(ops)
        e = next(e for e in s.applied if e["op"].get("id") == op["id"])
        after = vol(s)
        out.append((op["id"], e["status"], None if before is None or after is None else round(after - before, 2),
                    e.get("message", "")))
    return out


def object_names(s):
    return sorted(o.Name for o in s.doc.Objects)


def merging(tmp):
    say("\n######## 2. Merge: replay branch A's ops on top of branch B as it is now ########")
    ref = Session(str(Path(tmp) / "ref.FCStd"), fresh=True)
    where_made = {op: (st, dv) for op, st, dv, _ in op_effects(ref, COMMON, A_TAIL)}
    ref.close()
    say(f"A's ops where they were made: {where_made}")
    rows = []
    for name, b_tail in B_TAILS.items():
        say(f"\n--- B: {name} ---")
        s = Session(str(Path(tmp) / "merge.FCStd"), fresh=True)
        b_ops = COMMON + b_tail
        s.sync(b_ops)
        before_names, before_vol, before_mat = object_names(s), vol(s), s.model.body("b1").SSMaterial
        # Protection 1 (before): nothing in A's tail may reuse an ID B allocated (U02); checked here as a set.
        clash_ids = {o["id"] for o in A_TAIL} & {o["id"] for o in b_tail}
        t0 = time.perf_counter()
        effects = op_effects(s, b_ops, A_TAIL)
        t_merge = ms(t0)
        verdicts = []
        for op, st, dv, msg in effects:
            st0, dv0 = where_made[op]
            if st != "ok":
                v = f"FAILED ({msg})"
            elif dv0 is not None and dv is not None and abs(dv - dv0) < 0.05:
                v = "landed as made"
            else:
                v = f"landed differently (volume change {dv} vs {dv0} where made)"
            verdicts.append((op, v))
        mat = s.model.body("b1").SSMaterial
        fil = [f for f in s.model.body("b1").Group if f.TypeId == "PartDesign::Fillet"]
        radii = [round(float(f.Radius), 2) for f in fil]
        say(f"  merge took {t_merge} ms; ID clashes {clash_ids or 'none'}; material now {mat} (B had {before_mat}); fillet radii {radii}")
        for op, v in verdicts:
            say(f"    {op}: {v}")
        # Take it back inside the live document: sync to B's ops (FreeCAD undo). Nothing may be left behind (G10).
        t0 = time.perf_counter()
        how, _ = s.sync(b_ops)
        t_back = ms(t0)
        now = object_names(s)
        left = sorted(f"{n} ({s.doc.getObject(n).Label})" for n in set(now) - set(before_names)) + \
            sorted(f"lost {n}" for n in set(before_names) - set(now))
        say(f"  taken back by sync ({how}) in {t_back} ms: volume {vol(s)} (was {before_vol}), "
            f"objects differing {left or 'none'}, material {s.model.body('b1').SSMaterial}")
        # The scratch-copy way: save B, copy the file, merge in a second Session, throw it away.
        s.save()
        path = s.path
        s.close()
        scratch = str(Path(tmp) / "scratch.FCStd")
        t0 = time.perf_counter()
        shutil.copyfile(path, scratch)
        s2 = Session(scratch)
        t_open = ms(t0)
        t0 = time.perf_counter()
        s2.sync(b_ops + A_TAIL)
        t_apply = ms(t0)
        s2.close()
        say(f"  scratch copy: copy+open {t_open} ms, merge in one sync {t_apply} ms, original untouched")
        rows.append((name, t_merge, t_back, t_open, t_apply, "; ".join(f"{o}: {v}" for o, v in verdicts),
                     "none" if not left else left))

    # Protection 3 (rebase): B moved the board, so A's face points are 100 mm off. Shift them by the board's
    # placement change and try again.
    say("\n--- B: moved board, A's references moved with the board (rebased) ---")
    s = Session(str(Path(tmp) / "rebase.FCStd"), fresh=True)
    b_ops = COMMON + B_TAILS["moved board"]

    def shifted(op):
        import copy
        o = copy.deepcopy(op)
        for t in o.get("targets", []):
            if isinstance(t, dict):
                t["a"][1] += 100
                t["b"][1] += 100
        on = o.get("plane", {}).get("on")
        if on:
            on["point"][1] += 100
        return o
    effects = op_effects(s, b_ops, [shifted(o) for o in A_TAIL])
    for op, st, dv, msg in effects:
        say(f"    {op}: {st} volume change {dv} (where made {where_made[op][1]}) {msg}")
    s.close()

    say("\nSUMMARY 2 | B branch | merge ms (op by op) | take back ms | scratch open ms | scratch merge ms | "
        "verdicts | left behind")
    for r in rows:
        say("SUMMARY 2 | " + " | ".join(str(x) for x in r))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        re_apply(tmp)
        merging(tmp)
    say("\nH416 probe done")


if not globals().get('H416_NO_MAIN'):
    main()

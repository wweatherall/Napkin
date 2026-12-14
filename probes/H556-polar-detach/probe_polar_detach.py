"""H556 probe: compare today's broken PolarPattern detach tree against the target
Draft PolarArray (polar_link) + live single-board definition + outside-stack tree."""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "worker"))

import FreeCAD as App
from session import Session
from board_kinds import row_kind, outside_tip


def dump_tree(doc, model, title):
    print(f"\n=== {title} ===")
    print("Document objects:")
    for obj in doc.Objects:
        role = getattr(obj, "SSRole", "")
        bid = getattr(obj, "BodyId", "")
        ak = getattr(obj, "SSArrayKind", "")
        scope = getattr(obj, "SSOutsideScope", None)
        lo = getattr(obj, "LinkedObject", None)
        base = getattr(obj, "Base", None)
        extra = []
        if role:
            extra.append(f"SSRole={role}")
        if bid:
            extra.append(f"BodyId={bid}")
        if ak:
            extra.append(f"SSArrayKind={ak}")
        if lo is not None:
            extra.append(f"LinkedObject={lo.Name}")
        if base is not None and hasattr(base, "Name"):
            extra.append(f"Base={base.Name}")
        if scope is not None:
            extra.append(f"SSOutsideScope={scope.Name}")
        if hasattr(obj, "Occurrences"):
            extra.append(f"Occurrences={obj.Occurrences}")
        if hasattr(obj, "NumberPolar"):
            extra.append(f"NumberPolar={obj.NumberPolar}")
        if hasattr(obj, "VisibilityList"):
            extra.append(f"VisibilityList={list(obj.VisibilityList)}")
        if hasattr(obj, "Tip") and obj.Tip is not None:
            extra.append(f"Tip={obj.Tip.Name}")
        if getattr(obj, "SSOutsideTarget", ""):
            extra.append(f"SSOutsideTarget={obj.SSOutsideTarget}")
        print(f"  {obj.Name} ({obj.TypeId}, vis={obj.Visibility}): " + ", ".join(extra))
    print("Napkin boards:")
    for bid, b in sorted(model.bodies().items()):
        ref = model.board(b)
        sh = ref.world_shape()
        bb = sh.BoundBox
        vol = round(sh.Volume, 1) if not sh.isNull() else 0.0
        print(f"  {bid}: kind={ref.kind}, vol={vol}, "
              f"box=({bb.XMin:.1f},{bb.YMin:.1f},{bb.ZMin:.1f})-({bb.XMax:.1f},{bb.YMax:.1f},{bb.ZMax:.1f}), "
              f"solids={len(sh.Solids)}")


def make_ops():
    # Board p1 at [200, 0, 0], size 40x20x12, polar row of 4 over 90 deg (0, 30, 60, 90 deg).
    # p3 is at 60 deg: centre of p1 is (220, 10, 12), rotated 60 deg around Z ->
    # x = 220*cos(60) - 10*sin(60) = 110 - 8.660 = 101.340
    # y = 220*sin(60) + 10*cos(60) = 190.526 + 5 = 195.526
    return [
        dict(id="p-rect", type="rect", plane=dict(normal=[0, 0, 1], origin=[200, 0, 0]), size=[40, 20]),
        dict(id="p-pull", type="new_board", target=dict(rect="p-rect"), distance=12, body="p1"),
        dict(id="ring", type="rotate", targets=["p1"], centre=[0, 0, 0], axis=[0, 0, 1],
             angle=90, copy=True, count=3, divide=True, new_ids=["p2", "p3", "p4"]),
        # Outside cut on p3 (10x8 rect on top face of p3, pushed down 5 mm)
        dict(id="c-rect", type="rect", size=[10, 8],
             plane={"on": dict(body="p3", normal=[0, 0, 1], point=[101.34, 195.53, 12])}),
        dict(id="c-cut", type="push_pull", target=dict(rect="c-rect"), distance=-5, outside=True),
    ]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        # 1. Before detach + Today's detach
        s1 = Session(os.path.join(tmp, "today.FCStd"), fresh=True)
        ops = make_ops()
        s1.sync(ops)
        dump_tree(s1.doc, s1.model, "BEFORE DETACH (PolarPattern row of 4 + outside cut on p3)")

        s1.sync(ops + [dict(id="det", type="detach", targets=["p3"])])
        dump_tree(s1.doc, s1.model, "TODAY'S TREE AFTER DETACHING p3 (broken)")
        s1.close()

        # 2. Target tree: convert PolarPattern -> Draft PolarArray (polar_link),
        #    restore single-solid Body definition, detach p3 as App::Link,
        #    and put p3's outside cut on p3's own outside stack.
        s2 = Session(os.path.join(tmp, "target.FCStd"), fresh=True)
        s2.sync(ops)
        m = s2.model
        doc = s2.doc
        import Draft
        import json
        from board_kinds import linear_host_body, outside_dependents
        from common import V, add_props
        from naming import set_label

        p3 = m.body("p3")
        pp = p3.arr
        body = linear_host_body(pp)
        row_pl = body.Placement
        row_label = pp.Label
        step = m.polar_row_step(pp)
        ax_obj = pp.Axis[0] if getattr(pp, "Axis", None) else None
        local_centre = V(ax_obj.Placement.Base) if ax_obj is not None else V()
        local_axis = ax_obj.Placement.Rotation.multVec(V(0, 0, 1)) if ax_obj is not None else V(0, 0, 1)
        if getattr(pp, "Reversed", False):
            local_axis = -local_axis
        entries = m.draft_entries(pp)
        p3_pl = p3.Placement
        p3_label = p3.Label
        p3_hidden = p3.SSHidden

        # Capture post-pattern pushes (with their SSOutsideTarget before removal)
        post_feats = m.post_pattern_pushes(body, pp)
        push_targets = [getattr(f, "SSOutsideTarget", "") for f in post_feats]
        post_pushes = m.take_post_pattern_pushes(body, pp)
        for p, tgt in zip(post_pushes, push_targets):
            p["target"] = tgt

        # Strip PolarPattern and PolarAxis from Body
        base_feat = pp.BaseFeature
        pp_op, pp_source = pp.SSOp, pp.SSSource
        pp_dist = bool(getattr(pp, "Distributed", False))
        body.Tip = base_feat
        body.removeObject(pp)
        doc.removeObject(pp.Name)
        if ax_obj is not None and ax_obj.TypeId == "PartDesign::Line":
            body.removeObject(ax_obj)
            doc.removeObject(ax_obj.Name)
        if base_feat is not None:
            base_feat.Visibility = True
        body.AllowCompound = False
        body.SSRole = "definition"
        body.ComponentName = pp_source
        body.Placement = App.Placement()
        body.Visibility = False

        # Build Draft PolarArray (polar_link)
        App.setActiveDocument(doc.Name)
        n_slots = max((int(e.get("index", i)) for i, e in enumerate(entries)), default=0) + 1
        total_angle = step * n_slots if abs(abs(step * n_slots) - 360.0) < 1e-6 else step * max(n_slots - 1, 1)
        arr = Draft.make_polar_array(body, number=n_slots, angle=total_angle, center=local_centre, use_link=True)
        arr.Axis = local_axis
        arr.Label = row_label
        arr.Placement = row_pl
        arr.AlwaysSyncPlacement = True
        arr.ExpandArray = False
        body.Visibility = False

        # Mark p3 deleted in polar_link entries
        for e in entries:
            if e.get("id") == "p3":
                e["deleted"] = True
        add_props(arr, SSRole="array", SSArrayKind="polar_link", SSOp=pp_op, SSSource=pp_source,
                  Distributed=pp_dist, SSStepAngle=float(step), SSSpanAngle=float(total_angle),
                  SSMembers=json.dumps(entries, separators=(",", ":")))

        # Materialize standalone App::Link for p3
        link = m.new_link(body, "p3", p3_pl, array="", index=0)
        set_label(link, p3_label)
        link.SSHidden = p3_hidden

        # Restore p3's outside pushes onto link, and other pushes onto arr
        link_pushes = [p for p in post_pushes if p["target"] == "p3"]
        row_pushes = [p for p in post_pushes if p["target"] != "p3"]
        m.restore_post_pattern_pushes(arr, row_pushes, [])
        m.restore_post_pattern_pushes(link, link_pushes, [])
        m.sync_draft_visibility()
        doc.recompute()
        m.show_as_hidden()

        dump_tree(doc, m, "TARGET TREE AFTER DETACHING p3 (PolarArray + single-board definition + link outside stack)")

        # Verify editing p1 (source) reaches p3!
        top_p1 = dict(body="p1", normal=[0, 0, 1], point=[220, 10, 12])
        s2.model.op_push_pull(dict(id="edit-src", type="push_pull", target=dict(face=top_p1), distance=6))
        doc.recompute()
        dump_tree(doc, m, "TARGET TREE AFTER GROWING SOURCE p1 BY +6 mm (live G04 check)")
        s2.close()


if __name__ == "__main__":
    main()

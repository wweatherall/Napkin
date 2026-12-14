"""H556 FreeCAD-first probe: native polar row of 4 with an outside cut, then detach copy 3.
Shows today's tree vs the proposed tree."""
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "worker"))

import FreeCAD as App
import Draft
from board_kinds import outside_dependents, outside_member_shape, row_host
from common import V, add_props, board_label
from naming import set_label
from session import Session
from scenario.context import on_rect


def dump_tree(doc, label):
    print(f"\n=== {label} ===")
    for o in doc.Objects:
        tid = o.TypeId
        role = getattr(o, "SSRole", "")
        bid = getattr(o, "BodyId", "")
        arr = getattr(o, "SSArray", "")
        linked = getattr(o, "LinkedObject", None) or getattr(o, "Base", None)
        linked_name = linked.Name if linked is not None and hasattr(linked, "Name") else ""
        pl = getattr(o, "Placement", None)
        pl_s = f"({pl.Base.x:.2f},{pl.Base.y:.2f},{pl.Base.z:.2f}) rot={tuple(round(x, 4) for x in pl.Rotation.Q)}" if pl else ""
        extra = ""
        if tid == "PartDesign::PolarPattern":
            extra = f" Occ={o.Occurrences} Angle={o.Angle.Value} Mode={o.Mode} Offset={o.Offset.Value} Spacings={[round(s,2) for s in o.Spacings]} Members={getattr(o, 'SSMembers', '')}"
        elif getattr(o, "SSArrayKind", "") == "polar_link":
            extra = f" Num={o.NumberPolar} Angle={o.Angle.Value} Center=({o.Center.x:.1f},{o.Center.y:.1f},{o.Center.z:.1f}) Members={getattr(o, 'SSMembers', '')}"
        elif tid == "PartDesign::Body":
            kids = [c.Name for c in o.Group]
            extra = f" Tip={o.Tip.Name if o.Tip else None} AllowCompound={o.AllowCompound} Group={kids}"
        elif hasattr(o, "Shape") and not o.Shape.isNull():
            extra = f" Vol={o.Shape.Volume:.2f}"
        print(f"  {o.Name:20s} {tid:26s} role={role:14s} bid={bid:6s} arr={arr:14s} link={linked_name:10s} {pl_s}{extra}")


def proposed_detach_polar(m, bid):
    doc = m.doc
    member = m.body(bid)
    pp = member.arr
    body = row_host(pp)
    row_placement = body.Placement
    row_label = pp.Label
    pp_name = pp.Name
    pp_op = pp.SSOp
    pp_source = pp.SSSource
    pp_dist = bool(getattr(pp, "Distributed", False))
    step_angle = m.polar_row_step(pp)
    entries = m.draft_entries(pp)

    # Which post_pattern pushes affect the detached member vs remaining members?
    det_stock = m.board(member).upstream_shape()
    rem_stocks = [m.board(other).upstream_shape() for other in m.draft_row_members(pp) if other.BodyId != bid]
    det_affected = set()
    row_affected = set()
    for feat in m.post_pattern_pushes(body, pp):
        s_det = outside_member_shape(det_stock, feat)
        if abs((0.0 if s_det.isNull() else s_det.Volume) - det_stock.Volume) > 1e-3:
            det_affected.add(feat.SSOp)
        for rs in rem_stocks:
            s_rem = outside_member_shape(rs, feat)
            if abs((0.0 if s_rem.isNull() else s_rem.Volume) - rs.Volume) > 1e-3:
                row_affected.add(feat.SSOp)
                break

    det_placement = member.Placement
    det_label = member.Label
    det_hidden = member.SSHidden
    det_pulled = member.SSPulledFrom

    ax_obj = pp.Axis[0] if getattr(pp, "Axis", None) else None
    local_centre = V(ax_obj.Placement.Base) if ax_obj is not None else V()
    local_axis = ax_obj.Placement.Rotation.multVec(V(0, 0, 1)) if ax_obj is not None else V(0, 0, 1)
    if getattr(pp, "Reversed", False):
        local_axis = -local_axis

    outside = outside_dependents(pp)
    post_pattern = m.take_post_pattern_pushes(body, pp)
    m.rebind_outside_through(outside, pp_name, body)

    # Strip PolarPattern and PolarAxis from body -> clean single-board definition
    base_feat = pp.BaseFeature
    body.Tip = base_feat
    body.removeObject(pp)
    doc.removeObject(pp_name)
    if ax_obj is not None:
        body.removeObject(ax_obj)
        doc.removeObject(ax_obj.Name)
    if base_feat is not None:
        base_feat.Visibility = True
    body.AllowCompound = False
    body.SSRole = "definition"
    body.Placement = App.Placement()
    body.Visibility = False

    # Build Draft PolarArray (polar_link) with same slots, marking `bid` deleted
    by_idx = {int(e.get("index", i)): dict(e) for i, e in enumerate(entries)}
    max_idx = max(by_idx) if by_idx else 0
    n_total = max_idx + 1
    full_circle = n_total > 1 and abs(abs(step_angle * n_total) - 360.0) < 1e-6
    total_angle = step_angle * n_total if full_circle else step_angle * max(n_total - 1, 1)

    new_entries = []
    new_source = pp_source
    for idx in range(n_total):
        e = dict(by_idx.get(idx, {"id": f"{pp_source}_{idx + 1}", "index": idx, "label": board_label(f"{pp_source}_{idx + 1}"),
                                  "hidden": False, "external": False, "deleted": True}))
        e.pop("nudge", None)
        e["station"] = ""
        if e.get("id") == bid:
            e["deleted"] = True
        new_entries.append(e)
    if new_source == bid:
        heir = next((e["id"] for e in new_entries if not e.get("deleted") and not e.get("external")), pp_source)
        new_source = heir
    body.ComponentName = new_source

    App.setActiveDocument(doc.Name)
    pa = Draft.make_polar_array(body, number=n_total, angle=total_angle, center=local_centre, use_link=True)
    pa.Axis = local_axis
    pa.Label = row_label
    pa.Placement = row_placement
    pa.AlwaysSyncPlacement = True
    pa.ExpandArray = False
    body.Visibility = False
    add_props(pa, SSRole="array", SSArrayKind="polar_link", SSOp=pp_op, SSSource=new_source,
              Distributed=pp_dist, SSStepAngle=float(step_angle), SSSpanAngle=float(total_angle),
              SSMembers=json.dumps(new_entries, separators=(",", ":")))

    asm = m.assembly_of(body)
    if asm is not None:
        asm.removeObject(body)
        asm.addObject(pa)
        m.bind_row_to_assembly(pa, asm)

    for o in list(doc.Objects):
        if getattr(o, "SSArray", "") == pp_name:
            o.SSArray = pa.Name
            m._bind_external_to_draft_row(o, pa, int(getattr(o, "SSArrayIndex", 0)))

    # Create detached App::Link to single-board definition `body`
    link = m.new_link(body, bid, det_placement, array="", index=0)
    set_label(link, det_label)
    link.SSHidden = det_hidden
    if det_pulled:
        add_props(link, SSPulledFrom=det_pulled)
    if asm is not None:
        asm.addObject(link)
        m.bind_assembly_member(link, asm)

    row_pushes = [p for p in post_pattern if p["oid"] in row_affected]
    det_pushes = [p for p in post_pattern if p["oid"] in det_affected]
    unused_pushes = [p for p in post_pattern if p["oid"] not in row_affected and p["oid"] not in det_affected]
    for p in unused_pushes:
        doc.removeObject(p["sketch"].Name)

    m.restore_post_pattern_pushes(pa, row_pushes, outside)
    m.rebind_outside_row(outside, body, pa)

    # Restore detached copy's outside pushes on `link`
    doc.recompute()
    for p in det_pushes:
        sketch = p["sketch"]
        if p["oid"] in row_affected:
            # Copy sketch if also used by row
            sketch = doc.copyObject(sketch, False)
        m._bind_outside_placement(sketch, link, p["pose"])
        direction = p["pose"].Rotation.multVec(V(0, 0, -1 if p["reversed_dir"] else 1))
        tool = m.extrusion(sketch, direction, p["depth"], "Outside tool")
        tool.DirMode = "Normal"
        tool.Reversed = p["reversed_dir"]
        tool.LengthRev = p["reverse"]
        m._stack_outside_tool(link, link, m._outside_input(link, link), tool, p["cut"], p["oid"])
        doc.recompute()
    return link


with tempfile.TemporaryDirectory() as tmp:
    fcstd = str(Path(tmp) / "probe.FCStd")
    s = Session(fcstd, fresh=True)
    ops = [
        dict(id="r1", type="rect", plane=dict(normal=[0, 0, 1], origin=[200, 0, 0]), size=[40, 20]),
        dict(id="b1", type="new_board", target=dict(rect="r1"), distance=12, body="p1"),
        dict(id="ring", type="rotate", targets=["p1"], centre=[0, 0, 0], axis=[0, 0, 1],
             angle=90, copy=True, count=3, divide=True, new_ids=["p2", "p3", "p4"]),
    ]
    s.sync(ops)
    p3_bb = s.model.board("p3").world_shape().BoundBox
    cx = (p3_bb.XMin + p3_bb.XMax) / 2
    cy = (p3_bb.YMin + p3_bb.YMax) / 2
    ops_cut = ops + [
        on_rect("c_rect", "p3", [0, 0, 1], [cx, cy, 12], [6, 6]),
        dict(id="c_cut", type="push_pull", target=dict(rect="c_rect"), distance=-5, outside=True),
    ]
    s.sync(ops_cut)
    for bid in ("p1", "p2", "p3", "p4"):
        sh = s.model.board(bid).world_shape()
        print(f"  before detach {bid}: vol={sh.Volume:.2f} bb=({sh.BoundBox.XMin:.2f},{sh.BoundBox.YMin:.2f},{sh.BoundBox.ZMin:.2f})..({sh.BoundBox.XMax:.2f},{sh.BoundBox.YMax:.2f},{sh.BoundBox.ZMax:.2f})")

    # 1. Today's tree
    s.sync(ops_cut + [dict(id="det", type="detach", targets=["p3"])])
    dump_tree(s.doc, "AFTER DETACH (TODAY)")

    # 2. Undo back to before detach, then run proposed_detach_polar
    s.sync(ops_cut)
    proposed_detach_polar(s.model, "p3")
    s.doc.recompute()
    dump_tree(s.doc, "AFTER DETACH (PROPOSED)")
    for bid in sorted(s.model.bodies()):
        sh = s.model.board(bid).world_shape()
        print(f"  proposed after detach {bid}: vol={sh.Volume:.2f} bb=({sh.BoundBox.XMin:.2f},{sh.BoundBox.YMin:.2f},{sh.BoundBox.ZMin:.2f})..({sh.BoundBox.XMax:.2f},{sh.BoundBox.YMax:.2f},{sh.BoundBox.ZMax:.2f})")

    # 3. Source edit reaches detached board!
    s.model.op_push_pull(dict(id="src_pull", type="push_pull",
                              target=dict(face=dict(body="p1", normal=[0, 0, 1], point=[220, 10, 12])), distance=4))
    s.doc.recompute()
    print("\nAfter source pull +4mm:")
    for bid in sorted(s.model.bodies()):
        sh = s.model.board(bid).world_shape()
        print(f"  {bid}: vol={sh.Volume:.2f} zmax={sh.BoundBox.ZMax:.2f}")
    s.close()

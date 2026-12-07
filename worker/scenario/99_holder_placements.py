"""A47: native row/assembly positions, member offsets, and take-over without geometry changes."""
from pathlib import Path

from object_properties import inspect
from scenario.context import snap
from session import Session

requires = ()


def plank(body, at):
    rect = body + "-rect"
    return [dict(id=rect, type="rect", plane=dict(normal=[0, 0, 1], origin=at), size=[70, 50]),
            dict(id=body + "-pull", type="new_board", target=dict(rect=rect), distance=18, body=body)]


def run(ctx):
    s = Session(None)
    model, check = s.model, ctx.check
    base = plank("source", [120, 30, 0])
    row = base + [dict(id="array", type="move", targets=["source"], copy=True,
                       count=3, vector=[200, 0, 0], new_ids=["copy2", "copy3", "copy4"])]
    try:
        s.sync(row)
        holder = model.row_slot(model.body("copy2"))
        before = snap(s)["boards"]
        check("A47 row holds a native position, with its original at zero",
              not hasattr(holder, "Origin") and list(model.row_position(holder)) == [120, 30, 0]
              and inspect(model, "source")["summary"]["location"] == {"label": "Offset", "value": [0, 0, 0]})
        group = dict(kind="row", source="source", members=list(before))
        check("A47 row properties show position, gap and count",
              inspect(model, "source", group)["summary"]["location"] ==
              dict(label="Position", value=[120, 30, 0], gap=[200, 0, 0], count=4))
        for op_type in ("delete", "make_unique"):
            s.sync(row + [dict(id="take-over", type=op_type, targets=["source"])])
            heir = model.body("copy2")
            after = snap(s)["boards"]
            check(f"A47 {op_type}: copy 2 takes over at zero and remaining slots renumber",
                  holder.SSSource == "copy2" and model.row_total_count(holder) == 3 and list(model.row_position(holder)) == [320, 30, 0]
                  and not heir.SSArray and heir.SSArrayIndex == 0 and model.body("copy3").SSArrayIndex == 1
                  and model.body("copy4").SSArrayIndex == 2)
            check(f"A47 {op_type}: take-over leaves every visible board in place",
                  all(after[bid] == before[bid] for bid in after))
            s.sync(row)
            holder = model.row_slot(model.body("copy2"))

        # A56: axial move keeps the row a native PartDesign::LinearPattern using per-gap Spacings
        nudge = row + [dict(id="nudge", type="move", targets=["copy2"], detach=True, vector=[35, 0, 0])]
        s.sync(nudge)
        holder = model.row_slot(model.body("copy2"))
        slot_properties = inspect(model, "copy2")["summary"]["location"]
        check("A47 axial move keeps its slot and reports one signed nudge",
              model.is_linear_row(holder)
              and slot_properties == dict(label="Offset", value=[235, 0, 0], slot=2, nudge=35)
              and model.body("copy2").SSArray == holder.Name)
        promoted = nudge + [dict(id="take-over", type="delete", targets=["source"])]
        nudged_positions = snap(s)["boards"]
        s.sync(promoted)
        check("A47 a nudged heir still takes over without moving the other boards",
              list(model.row_position(holder)) == [355, 30, 0]
              and all(snap(s)["boards"][bid] == nudged_positions[bid] for bid in ("copy2", "copy3", "copy4")))
        s.sync(nudge)
        holder = model.row_slot(model.body("copy2"))
        spaced = nudge + [dict(id="widen", type="property_edit", body="copy2", object=holder.Name,
                               property="Offset", mode="value", value="250 mm")]
        with ctx.affects("copy3", "copy4"):
            s.sync(spaced)
        check("A47 changing the gap retains the nudge in millimetres",
              snap(s)["boards"]["copy2"]["box"][0] == 405 and model.body("copy2").SSArrayNudge == 35)
        off = spaced + [dict(id="off-row", type="move", targets=["copy3"], detach=True, vector=[0, 60, 0])]
        name = model.body("copy3").Label
        adjacent = snap(s)["boards"]
        s.sync(off)
        moved_c3 = model.body("copy3")
        holder = model.row_slot(moved_c3)
        shown = snap(s)["boards"]
        entries, _ = s.export(str(Path(ctx.TESTDIR, "a47-slots")))
        source = next(b for b in entries if b["id"] == "source")
        check("A55 off-axis move converts to Point link array, keeps copy3 linked, and leaves the ghost slot",
              model.is_point_row(holder) and moved_c3.Label == name and moved_c3.SSArray == holder.Name
              and model.definition(moved_c3) is model.definition(model.body("source"))
              and source["empty_slots"] == [[500, 0, 0]] and shown["copy3"]["box"][1] == 90
              and all(shown[bid] == adjacent[bid] for bid in ("source", "copy2", "copy4")))
        moved = off + [dict(id="row-shift", type="move", targets=["source"], vector=[0, 0, 25])]
        with ctx.affects("copy2", "copy3", "copy4"):
            s.sync(moved)
        check("A55 moving the original moves the Point array and all stations once",
              list(model.row_position(holder)) == [120, 30, 25]
              and snap(s)["boards"]["copy2"]["box"][:3] == (405, 30, 25)
              and snap(s)["boards"]["copy3"]["box"][:3] == (620, 90, 25))
    finally:
        s.close()

    s = Session(None)
    try:
        model = s.model
        loose = plank("far", [500, 70, 0]) + plank("near", [125, 25, 0])
        for box, anchor, position in ((False, "far", [500, 70, 0]), (True, "near", [125, 25, 0])):
            assembled = loose + [dict(id="assembly", type="make_assembly", targets=["far", "near"],
                                      new_id="frame", box=box)]
            s.sync(assembled)
            group = model.assemblies()["frame"]
            zero = inspect(model, anchor)["summary"]["location"]
            check(f"A47 {'box' if box else 'click'} selection chooses its assembly zero member",
                  group.SSAnchor == anchor and list(model.assembly_pose(group).Placement.Base) == position
                  and zero == dict(label="Offset", value=[0, 0, 0]))
            other = "far" if box else "near"
            surviving_board = snap(s)["boards"][other]
            s.sync(assembled + [dict(id="delete-anchor", type="delete", targets=[anchor])])
            check("A47 assembly take-over leaves the survivor in place",
                  group.SSAnchor == other and snap(s)["boards"][other] == surviving_board
                  and inspect(model, other)["summary"]["location"] == dict(label="Offset", value=[0, 0, 0]))
            s.sync(loose)

        nested = plank("row-source", [500, 30, 0]) + [
            dict(id="nested-row", type="move", targets=["row-source"], copy=True, count=2,
                 vector=[-200, 0, 0], new_ids=["row-copy2", "row-copy3"])]
        s.sync(nested)
        before = snap(s)["boards"]
        grouping = dict(id="nested-assembly", type="make_assembly", targets=list(before),
                        new_id="nested", box=True)
        s.sync(nested + [grouping])
        group = model.assemblies().get("nested")
        holder = model.row_slot(model.body("row-copy2"))
        pos_holder = model.linear_host_body(holder) if model.is_linear_row(holder) else holder
        check("A47 an assembly can anchor to a copy in a row it contains",
              group is not None and group.SSAnchor == "row-copy3"
              and list(model.assembly_pose(group).Placement.Base) == [100, 30, 0]
              and model.follows_motion(pos_holder, model.assembly_pose(group))
              and snap(s)["boards"] == before, s.status()[-1])
    finally:
        s.close()

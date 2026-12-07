"""H285 (T181): the Properties panel's values for a whole array, a copy and a board, read from FreeCAD and written
back through property_edit: each value matches FreeCAD's, each member edit lands on every copy and undoes, an
array's offset and span work each other out (times keeps the offset, divide the span), and typing a copy's
position takes it out of its row."""
from pathlib import Path

from FreeCAD import Vector as V
from object_properties import inspect
from scenario.context import on_rect, ok
from session import Session

requires = ()


def run(ctx):
    path = str(Path(ctx.S.path).with_name("panel-values.FCStd"))
    s = Session(path, fresh=True)
    hexagon = dict(id="hex", type="polygon", plane=dict(origin=[800, 0, 0], normal=[0, 0, 1]), radius=40, sides=6)
    prism = dict(id="pull", type="new_board", target=dict(rect="hex"), distance=20, body="prism")
    rectangle = on_rect("hole", "prism", [0, 0, 1], [795, -5, 20], [10, 10])
    cut = dict(id="cut", type="push_pull", target=dict(rect="hole"), distance=-20, through=True)
    copy = dict(id="row", type="move", targets=["prism"], vector=[100, 0, 0], copy=True,
                count=3, new_ids=["prism2", "prism3", "prism4"])
    members = ["prism", "prism2", "prism3", "prism4"]
    group = dict(kind="row", source="prism", members=members)
    shape = [hexagon, prism, rectangle, cut, copy]

    def values(body="prism", compound=None):
        summary = inspect(s.model, body, compound, applied=s.applied)["summary"]
        return {f"{sec['key']}/{f['key']}": f for sec in summary["values"] for f in sec["fields"]}, summary

    def edit(oid, field, text, body="prism"):
        e = field["edit"]
        return dict(id=oid, type="property_edit", body=body, object=e["object"], property=e["property"],
                    value=e["template"].replace("{}", text), mode="value", expected=e["expected"])

    def box(bid):
        return s.model.world_shape(s.model.body(bid)).BoundBox

    def solid_at(bid, point):
        return s.model.world_shape(s.model.body(bid)).isInside(V(*point), 1e-6, True)

    def near(a, b):
        return abs(a - b) < 1e-6

    try:
        with ctx.model("panel values"):
            s.sync(shape)
            ctx.check("panel values: the hexagon prism, its hole and its row build", *ok(s.status(), 5)[1:])
            row, row_summary = values(compound=group)
            sizes = [box(b) for b in members]
            holder = s.model.row_slot(s.model.body("prism2"))
            ctx.check("panel values: an array's Number is the boards in it (I87)",
                      row["array/number"]["value"] == 4 and row_summary["values"][0]["note"] == "made with ×3", row)
            ctx.check("panel values: offset and span are FreeCAD's spacing and the last copy's distance",
                      near(row["array/offset.x"]["value"], sizes[1].XMin - sizes[0].XMin)
                      and near(row["array/span.x"]["value"], sizes[3].XMin - sizes[0].XMin), row)
            ctx.check("panel values: a times array's span is calculated from the offset",
                      row["array/span.x"]["calculated"] and row["array/span.x"]["source"] == "= 3 × {0}"
                      and not row["array/offset.x"]["calculated"], row["array/span.x"])
            pos_holder = s.model.linear_host_body(holder) if s.model.is_linear_row(holder) else holder
            ctx.check("panel values: the row holds the position, Board 1 sits at its start (A47)",
                      [row[f"position/position.{c}"]["value"] for c in "xyz"] == list(pos_holder.Placement.Base)
                      and row["position/position.x"]["edit"]["object"] == pos_holder.Name, row)
            sketch = s.model.doc.getObject(row["shape/shape.radius"]["edit"]["object"])
            _, _, _, _, radius, sides = s.model.polygon_world(sketch)
            ctx.check("panel values: the member's hexagon, pull and hole read FreeCAD's values",
                      near(row["shape/shape.radius"]["value"], radius) and row["shape/shape.sides"]["value"] == sides
                      and near(row["pull/pull.length"]["value"], sizes[0].ZLength)
                      and (row["feature1/feature1.length"]["value"], row["feature1/feature1.width"]["value"]) == (10, 10)
                      and row["feature1/feature1.depth"]["calculated"], row)
            ctx.check("panel values: the array says member edits change all four",
                      row_summary["shared"] == "Changes here change all 4", row_summary.get("shared"))
            copy_values, copy_summary = values("prism2")
            ctx.check("panel values: a copy's position comes from the row, typed as a move",
                      all(copy_values[f"position/position.{c}"]["calculated"]
                          and copy_values[f"position/position.{c}"]["source"] == "from the row"
                          and copy_values[f"position/position.{c}"]["edit"]["type"] == "move" for c in "xyz")
                      and [b["action"] for b in copy_summary["values"][-1]["buttons"]] == ["detach", "select_row"],
                      copy_values)

            with ctx.affects(*members):
                s.sync(shape + [edit("radius", row["shape/shape.radius"], "50 mm")])
                ctx.check("panel values: a member's radius edit lands on every copy",
                          all(near(box(b).XLength, 100) for b in members), [box(b).XLength for b in members])
                s.sync(shape)
                ctx.check("panel values: undo puts the radius back on every copy",
                          all(near(box(b).XLength, 80) for b in members), [box(b).XLength for b in members])
                s.sync(shape + [edit("pull_len", row["pull/pull.length"], "30")])
                ctx.check("panel values: a pull edit lands on every copy",
                          all(near(box(b).ZLength, 30) for b in members), [box(b).ZLength for b in members])
                s.sync(shape)
                s.sync(shape + [edit("hole_x", row["feature1/feature1.x"], "10")])
                ctx.check("panel values: moving the rectangle on its face moves every copy's hole",
                          all(solid_at(b, (box(b).Center.x, 0, 10)) and not solid_at(b, (box(b).Center.x + 15, 0, 10))
                              for b in members))
                s.sync(shape)
                ctx.check("panel values: undo puts the hole back",
                          all(not solid_at(b, (box(b).Center.x, 0, 10)) for b in members))
                rect = s.model.doc.getObject(row["feature1/feature1.rotation"]["edit"]["object"])
                centre = rect.Placement.multVec(V(5, 5, 0))
                s.sync(shape + [edit("turn", row["feature1/feature1.rotation"], "30")])
                turned, after = values()
                ctx.check("panel values: turning a rectangle turns it about its middle",
                          near(turned["feature1/feature1.rotation"]["value"], 30)
                          and (rect.Placement.multVec(V(5, 5, 0)) - centre).Length < 1e-6, turned["feature1/feature1.rotation"])
                s.sync(shape)

                s.sync(shape + [edit("span", row["array/span.x"], "600 mm")])
                spaced, _ = values(compound=group)
                ctx.check("panel values: typing a times array's span works out its offset",
                          near(spaced["array/offset.x"]["value"], 200) and near(spaced["array/span.x"]["value"], 600)
                          and near(box("prism4").XMin - box("prism").XMin, 600), spaced)
                s.sync(shape + [edit("offset", row["array/offset.x"], "150")])
                spaced, _ = values(compound=group)
                ctx.check("panel values: typing the offset works out the span",
                          near(spaced["array/span.x"]["value"], 450) and near(box("prism4").XMin - box("prism").XMin, 450),
                          spaced)
                s.sync(shape + [edit("row_x", row["position/position.x"], "1000")])
                ctx.check("panel values: the row's position moves every board",
                          all(near(box(b).XMin, before.XMin + 200) for b, before in zip(members, sizes)))
                s.sync(shape)
                ctx.check("panel values: undo puts the row back",
                          all(near(box(b).XMin, before.XMin) for b, before in zip(members, sizes)))

            out = dict(id="out", type="move", targets=["prism3"], vector=[0, 250, 0], detach=True)
            s.sync(shape + [out])
            ctx.check("panel values: a copy's typed position moves its station in a Point link array",
                      s.model.is_point_row(s.model.row_slot(s.model.body("prism3")))
                      and near(box("prism3").YMin, sizes[2].YMin + 250)
                      and near(box("prism4").XMin, sizes[3].XMin), values("prism3")[0]["position/position.y"])
            s.sync(shape)
            ctx.check("panel values: undo puts the copy back in its LinearPattern row",
                      s.model.is_linear_row(s.model.row_slot(s.model.body("prism3"))))

            divided = dict(copy, id="split", divide=True)
            s.sync([hexagon, prism, rectangle, cut, divided])
            split, split_summary = values(compound=group)
            ctx.check("panel values: a divided array's offset is calculated from its span",
                      split["array/offset.x"]["calculated"] and split["array/offset.x"]["source"] == "= {0} / 3"
                      and near(split["array/offset.x"]["value"], 100 / 3) and near(split["array/span.x"]["value"], 100)
                      and split_summary["values"][0]["note"] == "made with /3", split)
            with ctx.affects(*members):
                s.sync([hexagon, prism, rectangle, cut, divided, edit("split_off", split["array/offset.x"], "50")])
                split, _ = values(compound=group)
                ctx.check("panel values: typing a divided array's offset works out its span",
                          near(split["array/span.x"]["value"], 150) and near(box("prism4").XMin - box("prism").XMin, 150),
                          split)
    finally:
        s.close()

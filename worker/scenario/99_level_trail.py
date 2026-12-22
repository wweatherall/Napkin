"""H284: construction names, journalled labels, and containment paths."""
from pathlib import Path

from common import add_props
from naming import ModelNames
from object_properties import inspect
from scenario.context import on_rect, ok
from session import Session

requires = ()


def run(ctx):
    path = str(Path(ctx.S.path).with_name("names-and-history.FCStd"))
    s = Session(path, fresh=True)
    hexagon = dict(id="hex", type="polygon", plane=dict(origin=[800, 0, 0], normal=[0, 0, 1]),
                   radius=40, sides=6)
    prism = dict(id="pull", type="new_board", target=dict(rect="hex"), distance=20, body="prism")
    rectangle = on_rect("hole", "prism", [0, 0, 1], [795, -5, 20], [10, 10])
    cut = dict(id="cut", type="push_pull", target=dict(rect="hole"), distance=-20, through=True)
    copy = dict(id="row", type="move", targets=["prism"], vector=[100, 0, 0], copy=True,
                count=3, new_ids=["prism2", "prism3", "prism4"])
    group = dict(kind="row", source="prism", members=["prism", "prism2", "prism3", "prism4"])

    def summary(body="prism", compound=None):
        return inspect(s.model, body, compound, applied=s.applied)["summary"]

    try:
        s.sync([hexagon, prism])
        base = summary()
        ctx.check("uncut hexagon names the prism and its two steps",
                  (base["label"], base["history"]) == ("Hexagonal prism", ["Hexagon", "Pull"]), base)
        shape = [hexagon, prism, rectangle, cut, copy]
        s.sync(shape)
        name, history = "Hexagonal prism with a rectangular hole", ["Hexagon", "Pull", "Rectangle", "Cut"]
        ctx.check("all five construction operations succeed", *ok(s.status(), 5)[1:])
        board, array = summary(), summary(compound=group)
        ctx.check("cut prism names its rectangular hole", board["label"] == name and board["history"] == history, board)
        ctx.check("array title counts its original and history ends in Array",
                  array["label"] == f"Array of 4 {name}" and array["history"] == history + ["Array"], array)
        member = summary("prism2")
        ctx.check("array copy reports its full array and component path",
                  [x["label"] for x in member["path"]] == ["Model", f"Array of 4 {name}", name]
                  and member["history"] == history + ["Array"], member)
        op = dict(id="name", type="rename", **board["rename"], label="Spindle blank")
        s.sync(shape + [op])
        ctx.check("rename lives in the object's Label and appears in array and trail",
                  s.model.body("prism").Label == "Spindle blank" and summary()["label"] == "Spindle blank"
                  and summary()["path"][-1]["label"] == "Spindle blank"
                  and summary(compound=group)["label"] == "Array of 4 Spindle blank", summary())
        s.save()
        s.close()
        s = Session(path)
        ctx.check("reopen keeps the name and construction history",
                  summary()["label"] == "Spindle blank" and summary()["history"] == history, summary())
        s.sync(shape)
        ctx.check("undo after reopen restores the description", summary()["label"] == name, summary())
        s.sync(shape + [op, dict(op, id="clear", label="")])
        ctx.check("clearing the label restores the description",
                  summary()["label"] == name, summary())
        s.sync(shape + [op])
        ctx.check("undo clear restores the given name", summary()["label"] == "Spindle blank", summary())
        s.sync(shape + [op, dict(op, id="same_name")])
        how, _ = s.sync(shape + [op])
        ctx.check("undo of a repeated rename keeps the previous native transaction",
                  how == "undid 1, applied 0" and summary()["label"] == "Spindle blank")
        copy_name = dict(id="same_as_other", type="rename", **member["rename"], label="Spindle blank")
        s.sync(shape + [op, copy_name])
        ctx.check("two parts can have the same exact given name",
                  s.model.body("prism").Label == s.model.body("prism2").Label == "Spindle blank")
        array_op = dict(id="name_array", type="rename", **array["rename"], label="Spindles")
        s.sync(shape + [array_op])
        ctx.check("array rename reaches the path and the header",
                  summary()["path"][1]["label"] == "Spindles" and summary(compound=group)["label"] == "Spindles")
    finally:
        s.close()

    nested = Session(None)
    try:
        doc = nested.doc
        children = [
            ("OuterRow", "array", "Outer array", "App::DocumentObjectGroup"),
            ("Case", "component", "Case", "App::Part"),
            ("Fittings", "group", "Fittings", "App::DocumentObjectGroup"),
            ("InnerRow", "array", "Inner array", "App::DocumentObjectGroup"),
            ("Prism", "body", "Prism", "PartDesign::Body"),
            ("Outline", "drawing", "Outline", "Sketcher::SketchObject"),
        ]
        parent = None
        objects = []
        for key, role, label, type_id in children:
            obj = doc.addObject(type_id, key)
            obj.Label = label
            add_props(obj, SSRole=role)
            if role == "array":
                add_props(obj, SSArrayKind="ortho")
            if role == "body":
                add_props(obj, BodyId="piece")
            if role == "drawing":
                add_props(obj, RectId="outline")
            if parent is not None:
                parent.addObject(obj)
            parent = obj
            objects.append(obj)
        names = ModelNames(nested.model, nested.applied)
        levels = ["model", "row", "component", "group", "row", "component", "drawing"]
        labels = ["Model", *(child[2] for child in children)]
        for depth, obj in enumerate(objects, 2):
            trail = names.path(obj)
            ctx.check(f"native nesting reports all {depth} levels at depth {depth - 1}",
                      [level["kind"] for level in trail] == levels[:depth]
                      and [level["label"] for level in trail] == labels[:depth], trail)
        ctx.check("the exported path reaches the drawing through both arrays",
                  names.paths()["outline"] == names.path(objects[-1]), names.paths())
    finally:
        nested.close()

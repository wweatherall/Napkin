"""H784: what a Trim does to the boards it cuts, on the door's and the table's own ops (H781, H782).
Run: probes/H784-trim-steps/run.sh repro.py [case ...]   (OLD=1: the Trim of before H784). Each case prints what it measured; nothing is written to the models."""
import os
import sys
import tempfile
import traceback
from pathlib import Path

ROOT = Path(os.environ.get("NAPKIN_ROOT") or Path(__file__).resolve().parents[2])
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "worker"))
import FreeCAD as App
import journal_file
from session import Session as _Session

IN = 25.4


class Session(_Session):
    """Trims go in as the window sends them now, with `cutters`; OLD=1 sends them as it did before H784."""

    def sync(self, ops, *args, **kw):
        if not os.environ.get("OLD"):
            pairs = ("b13", "b18")             # the table's linked aprons cut two at a time
            ops = [dict(o, cutters=2 if o["targets"][0].split("_")[0] in pairs and len(o["targets"]) > 2 else 1)
                   if o["type"] == "solid" and o["kind"] == "trim" else o for o in ops]
        return super().sync(ops, *args, **kw)


def ops_of(name):
    return journal_file.read_journal(str(ROOT / "probes/builds" / name / f"{name}.FCStd"))["ops"]


def board(ops, short):
    """The full BodyId of a board the log calls b1, b2..."""
    for op in ops:
        for bid in [op.get("body")] + list(op.get("new_ids", [])):
            if isinstance(bid, str) and bid.split("_")[0] == short:
                return bid
    raise KeyError(short)


def measure(s, names):
    out = {}
    for short, bid in names.items():
        obj = s.model.bodies().get(bid)
        if obj is None:
            continue
        sh = s.model.world_shape(obj)
        b = sh.BoundBox
        out[short] = (sh, [round(v / IN, 3) for v in (b.XMin, b.XMax, b.YMin, b.YMax, b.ZMin, b.ZMax)], sh.Volume / IN ** 3)
    return out


def overlaps(m, floor=1e-3):
    keys = sorted(m)
    out = []
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if m[a][0].BoundBox.intersect(m[b][0].BoundBox):
                v = m[a][0].common(m[b][0]).Volume / IN ** 3
                if v > floor:
                    out.append(f"{a}x{b} {v:.3f}in3")
    return out


def show(s, names, title):
    m = measure(s, names)
    print(f"-- {title}")
    for k, (sh, box, vol) in m.items():
        o = s.model.body(names[k])
        ties = [t["id"].split(":", 2)[-1] if t["kind"] != "trim" else "trim" for t in s._collect_ties().get(names[k], [])]
        steps = [f.TypeId.split("::")[-1] for f in getattr(s.model.board(o).definition, "Group", ()) if f.isDerivedFrom("PartDesign::Feature")]
        print(f"  {k:4} {o.TypeId.split('::')[-1]:9} x {box[0]:.3f}..{box[1]:.3f} y {box[2]:.3f}..{box[3]:.3f} z {box[4]:.2f}..{box[5]:.2f} vol {vol:.3f} steps {steps} ties {ties}")
    print("  overlaps:", overlaps(m) or "none")
    return m


def failed(s, since=0):
    return [(x.get("id", "")[:8], x.get("message")) for x in s.status()[since:] if x["status"] != "ok"]


def cycle(s):
    """FreeCAD's own answer, after a save and a reopen: is the graph a DAG?"""
    path = os.path.join(tempfile.mkdtemp(), "m.FCStd")
    s.doc.saveCopy(path)
    d = App.openDocument(path, True)
    try:
        d.recompute(None, True)
        order = getattr(d, "TopologicalSortedObjects", [])
        errs = [o.Name for o in d.Objects if not o.isValid()]
        loops = []
        for o in d.Objects:
            try:
                if o in o.OutListRecursive:
                    loops.append(o.Name)
            except Exception as e:
                loops.append(f"{o.Name}: {e}")
        return f"sorted {len(order)}/{len(d.Objects)}, in a loop: {loops}, invalid: {errs}"
    except Exception as e:
        return f"raised: {e}"
    finally:
        App.closeDocument(d.Name)


def move(bid, x, oid="h784_mv"):
    return dict(id=oid, type="move", targets=[bid], vector=[x, 0.0, 0.0])


def case_door_after_stiles():
    """Row 'width-34': a stile moved 2" with the stiles trimmed and the rails not yet."""
    ops = ops_of("raised-panel-door")
    n = {k: board(ops, k) for k in ("b1", "b2", "b3", "b4", "b5", "b6", "b7")}
    s = Session("")
    s.sync(ops[:139])
    show(s, n, "door, six stile trims")
    s.sync(ops[:139] + [move(n["b2"], 50.8)])
    print("  failed:", failed(s, 139))
    show(s, n, "right stile moved 2 in")
    s.close()


def case_door_after_rails():
    """Row 38: the same after the muntins trimmed the rails."""
    ops = ops_of("raised-panel-door")
    n = {k: board(ops, k) for k in ("b1", "b2", "b3", "b4", "b5", "b6", "b7", "b10", "b11", "b12", "b13")}
    s = Session("")
    s.sync(ops)
    print("  failed ops:", failed(s))
    show(s, n, "door, finished")
    print("  graph:", cycle(s))
    s.sync(ops + [move(n["b2"], 50.8)])
    print("  failed:", failed(s, len(ops)))
    show(s, n, "right stile moved 2 in")
    s.close()


def mirror_case(targets_list, moved, dx, upto=133):
    ops = ops_of("raised-panel-door")
    n = {k: board(ops, k) for k in ("b1", "b2", "b3")}
    base = [o for i, o in enumerate(ops[:upto]) if i not in (27, 28)]
    s = Session("")
    trims = [dict(id=f"h784_t{i}", type="solid", kind="trim", targets=[n[k] for k in t], inside=False, follow=True)
             for i, t in enumerate(targets_list)]
    s.sync(base + trims)
    print("  trims:", [(x["status"], x.get("message")) for x in s.status()[len(base):]])
    show(s, n, f"trims {targets_list} on the mirrored pair")
    print("  graph:", cycle(s))
    s.sync(base + trims + [move(n[moved], dx)])
    print("  move:", failed(s, len(base)))
    show(s, n, f"{moved} moved {dx / IN:g} in")
    print("  graph:", cycle(s))
    s.close()


def case_mirror_source():
    """b3 trims the original of the mirrored pair only."""
    mirror_case([["b3", "b1"]], "b1", -50.8)


def case_mirror_copy():
    """b3 trims the mirrored copy only."""
    mirror_case([["b3", "b2"]], "b2", 50.8)


def case_mirror_both():
    """Row 8 to 11: b3 trims both in one go."""
    mirror_case([["b3", "b1", "b2"]], "b1", -50.8)


def case_mirror_both_move_copy():
    """The same, the mirrored one moved."""
    mirror_case([["b3", "b1", "b2"]], "b2", 50.8)


def case_mirror_first_tenon():
    """Rows 7 to 11 as the log had it: only the right end tenoned yet, the pair trimmed as one."""
    mirror_case([["b3", "b1", "b2"]], "b2", 50.8, upto=41)


def case_mirror_first_tenon_copy():
    """The same with the mirrored stile alone as the target."""
    mirror_case([["b3", "b2"]], "b2", 50.8, upto=41)


def case_mirror_one_then_other():
    """One after the other."""
    mirror_case([["b3", "b1"], ["b3", "b2"]], "b2", 50.8)


def case_mirror_other_then_one():
    """The mirrored one first."""
    mirror_case([["b3", "b2"], ["b3", "b1"]], "b1", -50.8)


def case_table():
    """The table: all 8 trimmed; the legs' and aprons' links, then 4 in longer."""
    ops = ops_of("coffee-table")
    n = {k: board(ops, k) for k in ("b1", "b2", "b11", "b12", "b13", "b14", "b18", "b20", "b21")}
    s = Session("")
    s.sync(ops[:50])
    show(s, n, "table before the trims")
    s.sync(ops)
    print("  failed ops:", failed(s))
    show(s, n, "table, finished")
    print("  graph:", cycle(s))
    longer = [move(n["b2"], 101.6, "h784_a"), move(n["b12"], 101.6, "h784_b"), move(n["b20"], 101.6, "h784_c")]
    s.sync(ops + longer)
    print("  failed:", failed(s, len(ops)))
    show(s, n, "right legs and apron moved 4 in")
    s.close()


JOINTS = [("b13", "b1"), ("b13", "b2"), ("b14", "b11"), ("b14", "b12"), ("b18", "b1"), ("b18", "b11"), ("b20", "b2"), ("b20", "b12")]


def table_one_by_one(after, title, joints=JOINTS):
    ops = ops_of("coffee-table")
    n = {k: board(ops, k) for k in ("b1", "b2", "b11", "b12", "b13", "b14", "b18", "b20")}
    base = ops[:50] + [dict(id=f"h784_t{i}", type="solid", kind="trim", targets=[n[a], n[b]], inside=False, follow=True)
                       for i, (a, b) in enumerate(joints)]
    s = Session("")
    s.sync(base)
    print("  failed:", failed(s, 50))
    show(s, n, "one trim a joint")
    print("  graph:", cycle(s))
    more = after(s, n)
    s.sync(base + more)
    print("  failed:", failed(s, len(base)))
    show(s, n, title)
    s.close()


def case_table_one_by_one():
    """Each leg trimmed by itself, so each cut is stacked on its own linked copy; then 4 in longer by moving."""
    table_one_by_one(lambda s, n: [move(n["b2"], 101.6, "h784_a"), move(n["b12"], 101.6, "h784_b"), move(n["b20"], 101.6, "h784_c")],
                     "right legs and apron moved 4 in")


def case_table_longer_legs():
    """The same, then the shared leg made 1 in longer in Properties: every leg follows."""
    def after(s, n):
        d = s.model.board(s.model.body(n["b1"])).definition
        pad = next(f for f in d.Group if f.TypeId == "PartDesign::Pad")
        return [dict(id="h784_p", type="property_edit", body=n["b1"], object=pad.Name, property="Length", value="438.15 mm",
                     mode="value", expected=dict(value="412.75 mm", expression=""), default_unit="in")]
    table_one_by_one(after, "legs 1 in longer")


def case_table_36_to_40():
    """The brief's check: the table 4 in longer. The long aprons' shared length and the top's in Properties, the far legs moved."""
    ops = ops_of("coffee-table")
    n = {k: board(ops, k) for k in ("b1", "b2", "b11", "b12", "b13", "b14", "b18", "b20", "b21")}
    s = Session("")
    s.sync(ops)
    more = []
    for k in ("b13", "b21"):
        group = s.model.definition(s.model.body(n[k])).Group
        names = [(o.Name, c.Name, c.Value) for o in group if o.TypeId == "Sketcher::SketchObject" for c in o.Constraints if c.Name in ("Length", "Width")]
        print(" ", k, [(a, b, round(v / IN, 3)) for a, b, v in names])
        obj, prop, was = max(names, key=lambda x: x[2])
        more.append(dict(id=f"h784_e{k}", type="property_edit", body=n[k], object=obj, property=f"Constraints.{prop}", mode="value",
                         value=f"{was + 101.6} mm", expected=dict(value=f"{was} mm", expression=""), default_unit="in"))
    more += [move(n[k], 101.6, f"h784_{k}") for k in ("b2", "b12", "b20")]
    s.sync(ops + more)
    print("  failed:", failed(s, len(ops)))
    show(s, n, "40 in long")
    print("  graph:", cycle(s))
    s.sync(ops)
    show(s, n, "undone")
    s.close()


def saved_case(name, short, dx):
    """A saved file whose Trims are from before H784: opened, a board moved, saved and opened again."""
    import shutil
    path = os.path.join(tempfile.mkdtemp(), f"{name}.FCStd")
    shutil.copy(ROOT / "probes/builds" / name / f"{name}.FCStd", path)
    ops = ops_of(name)
    n = {o["body"].split("_")[0]: o["body"] for o in ops if isinstance(o.get("body"), str)}
    for o in ops:
        n.update({b.split("_")[0]: b for b in o.get("new_ids", [])})
    s = _Session(path)
    print("  opened:", {k: round(v[2], 3) for k, v in sorted(measure(s, n).items())})
    s.sync(ops + [move(n[short], dx)])
    print("  moved:", failed(s, len(ops)), {k: (round(v[2], 3), v[1][0], v[1][1]) for k, v in sorted(measure(s, n).items())})
    s.save()
    s.close()
    s = _Session(path)
    print("  reopened:", {k: round(v[2], 3) for k, v in sorted(measure(s, n).items())})
    s.close()


def case_saved_door():
    """The door's file as it is, its right stile moved 2 in."""
    saved_case("raised-panel-door", "b2", 50.8)


def case_saved_table():
    """The table's file as it is, one leg moved 4 in."""
    saved_case("coffee-table", "b2", 101.6)


def row_copy_case(out):
    """A row of three rails trimmed whole by a stile, then one copied or mirrored out of it."""
    def box_board(bid, x, y, z, w, d, h):
        return [dict(id=f"{bid}_r", type="rect", plane={"origin": [x, y, z], "normal": [0, 0, 1]}, size=[w, d]),
                dict(id=f"{bid}_p", type="new_board", target={"rect": f"{bid}_r"}, distance=h, body=bid)]
    base = (box_board("r0", 40, 60, 10, 200, 40, 20)
            + [dict(id="row", type="move", targets=["r0"], vector=[0, 180, 0], copy=True, count=2, new_ids=["r1", "r2"])]
            + box_board("stile", 0, 0, 0, 60, 1000, 14)
            + [dict(id="trim", type="solid", kind="trim", targets=["stile", "r0", "r1", "r2"], follow=True)])
    for rail in ("r0", "r1"):
        s = Session("")
        s.sync(base + [dict(out, targets=[rail])])
        vols = {b: round(s.model.world_shape(o).Volume, 1) for b, o in sorted(s.model.bodies().items())}
        print(f"  {out['type']} of {rail}: failed {failed(s)} volumes {vols}")
        s.close()


def case_row_copy():
    """The integrator's case: a rail copied out of a row that was trimmed whole."""
    row_copy_case(dict(id="cp", type="move", vector=[500, 0, 0], copy=True, count=1, new_ids=["c1"]))


def case_row_mirror():
    """The same, mirrored out."""
    row_copy_case(dict(id="mi", type="mirror", plane={"point": [600, 0, 0], "normal": [1, 0, 0]}, new_ids=["c1"], group="g1"))


CASES = {k[5:]: v for k, v in list(globals().items()) if k.startswith("case_")}
for name in [a for a in os.environ.get("CASES", "").split() if a] or list(CASES):
    print(f"\n===== {name}: {CASES[name].__doc__}")
    try:
        CASES[name]()
    except Exception:
        traceback.print_exc()
print("END", flush=True)
sys.stdout.flush()
os._exit(0)

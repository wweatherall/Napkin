"""H785: what a length typed in Properties does to later steps, on the hook's and the table's own ops (H780, H781).
Run: probes/H785-lengths-under-later-steps/run.sh repro.py [ops|top|hook|dims ...]; NAPKIN_ROOT=<checkout> picks main."""
import json
import os
import sys
import traceback
from pathlib import Path

ROOT = Path(os.environ.get("NAPKIN_ROOT") or Path(__file__).resolve().parents[2])
BUILDS = Path(__file__).resolve().parents[1] / "builds"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "worker"))
import journal_file
import object_properties
from session import Session


def ops_of(name, file=None):
    return journal_file.read_journal(str(BUILDS / name / f"{file or name}.FCStd"))["ops"]


def say(*a):
    print(*a, flush=True)


def box(s, bid):
    b = s.model.world_shape(s.model.body(bid)).BoundBox
    return [round(v, 3) for v in (b.XMin, b.XMax, b.YMin, b.YMax, b.ZMin, b.ZMax)]


def steps(s, bid):
    from feature_stack import board_shape_chain
    out = []
    for f in board_shape_chain(s.model.body(bid)):
        p = getattr(f, "Profile", None)
        at = [round(v, 2) for v in p[0].Placement.Base] if p else ""
        size = getattr(f, "Length", None)
        out.append(f"{f.Name} {f.Label!r} {round(size.Value, 3) if size is not None and p else ''} {at}")
    return out


def edit(s, bid, obj, prop, value):
    """Type `value` in a Properties cell; what the window would get back."""
    ops = [e["op"] for e in s.applied]
    op = dict(id=f"edit{len(ops)}", type="property_edit", body=bid, object=obj, property=prop, value=value, mode="value")
    return s.sync(ops + [op])


def statuses(s):
    e = s.applied[-1]
    return {k: v for k, v in e.items() if k not in ("op",)}


def cells(s, bid):
    summary = object_properties.inspect(s.model, bid)["summary"]
    dims = [(d["label"], round(d["value_mm"], 3), d["editable"]) for d in summary["dimensions"]]
    return dims


def case_ops():
    for name, file in (("print-part", "wall-hook"), ("coffee-table", None)):
        for op in ops_of(name, file):
            say(name, json.dumps(op)[:420])


def hook_ops(tail=True):
    """The hook as it stood at the log's row 13: the arm 35 long, all its fillets on."""
    ops = [o for o in ops_of("print-part", "wall-hook") if o["type"] != "property_edit" and "guide" not in o["type"]]
    down = lambda p: [p[0], p[1], p[2] - 10 if p[2] > 40 else p[2]]
    fillets = [o for o in ops if o["type"] == "fillet"]
    big = dict(fillets[2], targets=[dict(t, a=down(t["a"]), b=down(t["b"])) for t in fillets[2]["targets"]])
    return [o for o in ops if o["type"] != "fillet"] + fillets[:2] + ([big] if tail else [])


def top_ops():
    ops = ops_of("coffee-table")
    short = next(o["body"] for o in ops if o["type"] == "new_board" and o["body"].startswith("b21_"))
    rect = next(o["target"]["rect"] for o in ops if o.get("body") == short and o["type"] == "new_board")
    keep = [o for o in ops if o["id"] == rect or (o.get("body") == short and o["type"] == "new_board")]
    fil = next(o for o in ops if o["type"] == "fillet" and o["targets"][0]["body"] == short)
    # Drawn at the rectangle's own place: the recorded board was moved to (-1, -1, 16 1/4) first.
    d = (-417.189 + 25.4, 20.201 + 25.4, -412.75)
    sh = lambda p: [a + b for a, b in zip(p, d)]
    return keep + [dict(fil, targets=[dict(t, a=sh(t["a"]), b=sh(t["b"])) for t in fil["targets"]])], short


def fresh(ops):
    s = Session("")
    s.sync(ops)
    for e in s.applied:
        if e["status"] != "ok":
            say("  FIXTURE", e["op"]["type"], e["status"], e.get("reason", e.get("error")))
    return s


def look(s, bid, what):
    sh = s.model.world_shape(s.model.body(bid))
    e = s.applied[-1]
    say(f"  {what}: {e['status']} {e.get('message') or ''}")
    say(f"     box {box(s, bid)} volume {sh.Volume:.2f} solids {len(sh.Solids)} valid {sh.isValid()} dims {cells(s, bid)}")


def case_top():
    for to in ("40 in", "30 in", "24 in"):
        ops, bid = top_ops()
        s = fresh(ops)
        if to == "40 in":
            look(s, bid, "36 in")
            say("    ", steps(s, bid))
        sk = s.model.body(bid).Tip.Base[0].Profile[0].Name
        edit(s, bid, sk, "Constraints.Length", to)
        look(s, bid, "length " + to)
        s.close()


def case_hook():
    for tail in (True, False):
        for to in ("45", "25"):
            ops = hook_ops(tail)
            bid = ops[1]["body"]
            s = fresh(ops)
            if to == "45":
                look(s, bid, f"arm 35, side fillets {tail}")
                say("    ", steps(s, bid))
            edit(s, bid, "Pad001", "Length", to)
            look(s, bid, f"arm {to}")
            say("    ", steps(s, bid))
            s.close()


def case_words():
    """What a refusal says, in an inch model."""
    ops, bid = top_ops()
    for to, prop in (("1/2 in", "Constraints.Length"), ("1/4 in", "Length")):
        s = fresh(ops)
        s.units = "in-frac:1/16"
        pad = s.model.body(bid).Tip.Base[0]
        edit(s, bid, pad.Profile[0].Name if prop != "Length" else pad.Name, prop, to)
        look(s, bid, f"{prop} {to}")
        s.close()
    ops = hook_ops()
    bid = ops[1]["body"]
    for obj, prop, to in (("Pad001", "Length", "6"), ("Pad002", "Length", "1"), ("Fillet002", "Radius", "5"),
                          ("Sketch002", "Placement.Base.z", "60")):
        s = fresh(ops)
        s.units = "in-frac:1/16"
        edit(s, bid, obj, prop, to)
        look(s, bid, f"{obj}.{prop} {to}")
        s.close()


def case_dims():
    ops = hook_ops()
    bid = ops[1]["body"]
    s = fresh(ops)
    n = len(steps(s, bid))
    for step in range(1, n + 1):
        s.sync(ops + [dict(id="tip", type="set_board_tip", body=bid, step=step)])
        say(f"  step {step} {s.applied[-1]['status']} dims {cells(s, bid)} box {box(s, bid)}")
    s.close()


CASES = {n[5:]: f for n, f in list(globals().items()) if n.startswith("case_")}
for c in os.environ.get("CASES", "ops").split(","):
    say("==", c)
    try:
        CASES[c]()
    except Exception:
        traceback.print_exc()

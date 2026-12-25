"""One mode of the undo walk, inside freecadcmd. See README.md. Environment: MODE now|clean|candidate|valid|cuts|solids|worker,
MODEL door|stack, PART walk|jumps|refused."""
import json
import os
from pathlib import Path
import sys
import tempfile
import time

ROOT = Path(os.environ.get("NAPKIN_ROOT") or Path(__file__).resolve().parents[2])
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "worker"))
import FreeCAD as App
import session
from session import Session

MODE, MODEL, PART = os.environ["MODE"], os.environ["MODEL"], os.environ["PART"]
LOG = open(os.environ["RESULT"], "w")


def say(line):          # not stdout: FreeCAD's progress bar shares its lines
    LOG.write(line + "\n")
    LOG.flush()


LANE, LANES = map(int, os.environ.get("LANE", "1/1").split("/"))    # every LANES-th step or jump, for a long model
SPENT = []              # (wall ms, cpu ms) of each recompute after a take-back or an abort


CLEAN = {               # what each mode marks clean before the recompute
    "now": lambda o: False,
    "clean": lambda o: True,
    "candidate": lambda o: o.isDerivedFrom("PartDesign::Feature") or o.TypeId == "Sketcher::SketchObject",
    "valid": lambda o: o.isValid() and CLEAN["candidate"](o),      # a step with an error is built again
    "cuts": lambda o: CLEAN["candidate"](o) or o.TypeId == "Part::Cut",
    "solids": lambda o: CLEAN["cuts"](o) or o.TypeId == "PartDesign::Body",
}


def mark(doc):
    for o in doc.Objects:
        if CLEAN[MODE](o):
            o.purgeTouched()


class Watch:
    """Which objects FreeCAD builds, by type, with the time since the one before."""
    def __init__(self):
        self.seen, self.last = {}, 0

    def slotRecomputedObject(self, obj):
        now = time.perf_counter()
        n, ms = self.seen.get(obj.TypeId, (0, 0))
        self.seen[obj.TypeId] = n + 1, ms + (now - self.last) * 1000
        self.last = now


WATCH = Watch()


def recompute(doc):
    """The recompute under test, timed; the one Session does next finds nothing touched."""
    w, c = time.perf_counter(), time.process_time()
    mark(doc)
    WATCH.last = time.perf_counter()
    App.addDocumentObserver(WATCH)
    doc.recompute()
    App.removeDocumentObserver(WATCH)
    SPENT.append(((time.perf_counter() - w) * 1000, (time.process_time() - c) * 1000))


if MODE != "worker":    # "worker": the worker as it is, no patch (whole sync timed only)
    take_back, close = Session._take_back, Session._close_transaction

    def timed_take_back(self, entries):
        done = take_back(self, entries)
        if done:
            recompute(self.doc)
        return done

    def timed_close(self, abort):
        close(self, abort)
        if abort:
            recompute(self.doc)
    Session._take_back, Session._close_transaction = timed_take_back, timed_close


def num(v):
    return round(v, 5) + 0.0


def facts(doc):
    """Every object: its shape's numbers, its place, its numeric properties, and whether FreeCAD calls it clean."""
    out = {}
    for o in doc.Objects:
        f = {"touched": "Touched" in o.State, "valid": o.isValid()}
        for p in o.PropertiesList:
            v = getattr(o, p, None)
            if hasattr(v, "Value") and isinstance(v.Value, float):
                v = v.Value
            if isinstance(v, (int, float, str)) and p != "Uid":
                f[p] = num(v) if isinstance(v, float) else v
            elif hasattr(v, "Rotation"):
                f[p] = tuple(num(x) for x in v.toMatrix().A)
            elif type(v).__module__ == "Part" and hasattr(v, "isNull") and not v.isNull():
                b = v.BoundBox
                f[p] = (num(v.Volume), num(v.Area), len(v.Faces), len(v.Edges),
                        *(num(x) for x in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)))
                f[p + " names"] = tuple(sorted(getattr(v, "ElementReverseMap", {}) or {}))
        f.pop("Visibility", None)       # FreeCAD's undo leaves it; the worker sets a board's own (T28)
        out[o.Name] = f
    return out


def boards(s):
    out = {}
    for bid, o in s.model.bodies().items():
        v = s.model.world_shape(o)
        b = v.BoundBox
        out[bid] = {"world": (num(v.Volume), num(v.Area), len(v.Faces),
                              *(num(x) for x in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)))}
    return out


def same(a, b):
    if isinstance(a, tuple) and isinstance(b, tuple):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, float) and isinstance(b, float):
        return abs(a - b) <= max(2e-4, 1e-7 * abs(a))
    return a == b


def differences(want, got):
    out = [f"{n}: {'missing' if n in want else 'left over'}" for n in sorted(set(want) ^ set(got))]
    for n in sorted(set(want) & set(got)):
        bad = [p for p in sorted(set(want[n]) | set(got[n])) if not same(want[n].get(p), got[n].get(p))
               and not (p == "touched" and want[n][p])]     # some actions leave one touched today; undo cleans it
        out += [f"{n}.{p}" + ("" if "names" in p else f": {want[n].get(p)} -> {got[n].get(p)}") for p in bad]
    return out


def split(lines):
    names = [d for d in lines if d.split(":")[0].endswith(" names")]
    return [d for d in lines if d not in names], names


def door():
    return [st["op"] for st in json.loads((ROOT / "tests/door/william-five-panel-door.json").read_text())["steps"]]


def stack():
    """20 pockets, each its own depth so they don't share one Pocket, then fillet, chamfer, fillet; then the three
    actions the review timed: a cut, a side push and a thickness change."""
    top = lambda x, y, z=20: {"body": "b1", "normal": [0, 0, 1], "point": [x, y, z]}
    ops = [{"id": "r1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [600, 300]},
           {"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 20, "body": "b1"}]

    def pocket(n, x, y, depth, z=20):
        return [{"id": f"pr{n}", "type": "rect", "plane": {"on": top(x, y, z)}, "size": [30, 30]},
                {"id": f"pc{n}", "type": "push_pull", "target": {"rect": f"pr{n}"}, "distance": -depth}]
    for i in range(20):
        ops += pocket(i, 40 + 100 * (i % 5) + 10, 30 + 60 * (i // 5), 3 + 0.25 * i)
    edge = lambda a, b: [{"body": "b1", "a": a, "b": b}]
    ops += [{"id": "f1", "type": "fillet", "radius": 3, "targets": edge([0, 0, 20], [600, 0, 20])},
            {"id": "c1", "type": "chamfer", "size": 2, "targets": edge([0, 300, 20], [600, 300, 20])},
            {"id": "f2", "type": "fillet", "radius": 2, "targets": edge([0, 0, 0], [600, 0, 0])}]
    ops += pocket(20, 550, 100, 5)
    ops += [{"id": "side", "type": "resize_stock", "distance": 10,
             "target": {"face": {"body": "b1", "normal": [1, 0, 0], "point": [600, 150, 10]}}},
            {"id": "thick", "type": "resize_stock", "distance": 5, "target": {"face": top(20, 150)}}]
    return ops


OPS = door() if MODEL == "door" else stack()
BAD = [0, 0]


def report(name, want, got):
    wrong, names = split(differences(want, got))
    BAD[0] += bool(wrong)
    BAD[1] += bool(names)
    if wrong:
        say(f"WRONG {name}: " + "; ".join(wrong[:6]) + (f" (+{len(wrong) - 6})" if len(wrong) > 6 else ""))
    return not wrong


def state(s):
    return {**facts(s.doc), **{"board " + k: v for k, v in boards(s).items()}}


def timed(s, ops):
    SPENT.clear()
    w, c = time.perf_counter(), time.process_time()
    how, _ = s.sync(ops)
    return how, (time.perf_counter() - w) * 1000, (time.process_time() - c) * 1000, sum(x[1] for x in SPENT)


def walk():
    s = Session(None)
    rows = []
    for i in range(1, len(OPS) + 1):
        if i % LANES != LANE % LANES:
            continue
        s.sync(OPS[:i - 1])
        before = state(s)
        s.sync(OPS[:i])
        if s.status()[-1]["status"] != "ok":
            say("NOT OK", i, s.status()[-1])
        after = state(s)
        how, wall, cpu, part = timed(s, OPS[:i - 1])
        report(f"undo {i} {OPS[i-1]['type']} ({how})", before, state(s))
        s.sync(OPS[:i])
        report(f"redo {i} {OPS[i-1]['type']}", after, state(s))
        rows.append((cpu, wall, part, i, OPS[i - 1]["type"]))
    say(f"{sum(len(v) for f in before.values() for p, v in f.items() if p.endswith(' names'))} element names compared")
    say(f"{MODEL} {MODE} walk: {len(rows)} undos; sync cpu {sum(r[0] for r in rows):.0f} ms, wall "
          f"{sum(r[1] for r in rows):.0f} ms, recompute cpu {sum(r[2] for r in rows):.0f} ms; slowest "
          + ", ".join(f"{i} {t} {c:.0f}" for c, _, _, i, t in sorted(rows, reverse=True)[:4]))
    for kind, (n, ms) in sorted(WATCH.seen.items(), key=lambda x: -x[1][1])[:8]:
        say(f"  built after undo: {kind} x{n}, {ms:.0f} ms")
    s.close()


def jumps():
    first = next(op["body"] for op in OPS if op.get("body"))
    new = {"id": "after_undo", "type": "move", "targets": [first], "vector": [7, 3, 0]}
    s = Session(None)
    s.sync(OPS)
    full = state(s)
    for back in (1, 2, 3, 5, 8, 12, 18)[LANE - 1::LANES]:
        k = len(OPS) - back
        how, wall, cpu, part = timed(s, OPS[:k] + [new])
        live, fresh = state(s), Session(None)
        fresh.sync(OPS[:k] + [new])
        # A fresh build may name objects otherwise: compare the boards, then the live file with itself reopened.
        ok = report(f"{back} back and a move ({how})", boards(fresh), boards(s))
        fresh.close()
        with tempfile.TemporaryDirectory() as tmp:
            s.save_to(tmp + "/m.FCStd")
            opened = Session(tmp + "/m.FCStd")
            ok &= report(f"{back} back, saved and reopened", {k: v for k, v in live.items() if k.startswith("board ")},
                         {"board " + k: v for k, v in boards(opened).items()})
            opened.close()
        say(f"{MODEL} {MODE} jump {back}: {how}; {'right' if ok else 'WRONG'}; cpu {cpu:.0f} ms")
        s.sync(OPS)
        report(f"{back} forward again", {k: v for k, v in full.items() if k.startswith("board ")},
               {"board " + k: v for k, v in boards(s).items()})
    s.close()


def refused():
    """Actions refused at once, and ones refused only after FreeCAD has rebuilt the board (the costly kind)."""
    s = Session(None)
    s.sync(OPS)
    before = state(s)
    m = s.model
    for bid in list(m.bodies())[::4] if MODEL == "door" else ["b1"]:
        shape = m.world_shape(m.body(bid))
        e = max(shape.Edges, key=lambda e: e.Length)
        a, b = ([num(x) for x in v.Point] for v in e.Vertexes)
        bads = [{"id": "bad", "type": "fillet", "radius": r, "targets": [{"body": bid, "a": a, "b": b}]} for r in (19, 500)]
        for f in sorted((f for f in shape.Faces if f.Surface.TypeId == "Part::GeomPlane"), key=lambda f: -f.Area)[:3]:
            n, c = f.normalAt(0, 0), f.CenterOfMass
            span = max(abs(v.Point.sub(c).dot(n)) for v in shape.Vertexes)
            if MODEL == "stack":
                c = App.Vector(*{2: (20, 150, c.z), 0: (c.x, 150, 10), 1: (300, c.y, 10)}[
                    max(range(3), key=lambda k: abs(n[k]))])
            target = {"face": {"body": bid, "normal": [num(x) for x in n], "point": [num(x) for x in c]}}
            bads += [{"id": "bad", "type": "resize_stock", "distance": -num(span * k), "target": target}
                     for k in (0.7, 0.95, 1.5)]
        for bad in bads:
            how, wall, cpu, part = timed(s, OPS + [bad])
            st = s.status()[-1]
            if st["status"] == "failed":
                say(f"{MODEL} {MODE} refused {bad['type']} {bad.get('distance', bad.get('radius'))} on {bid[:6]}: "
                    f"cpu {cpu:.0f} ms, its recompute {part:.0f} ms; {st.get('message', '')[:70]}")
                report(f"refused {bad['type']} on {bid}", before, state(s))
            s.sync(OPS)
    s.close()


{"walk": walk, "jumps": jumps, "refused": refused}[PART]()
say(f"DONE {MODEL} {MODE} {PART}: {BAD[0]} wrong, {BAD[1]} with other element names")

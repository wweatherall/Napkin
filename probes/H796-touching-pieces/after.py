"""After the Trim: the stub trimmed too, copies made unique or deleted, and the bundle's op 73 against plain cuts."""
import json, os, sys
sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(here, "..", "..", "worker")]
import test_load  # noqa: F401
exec(open(os.path.join(here, "small.py")).read().split("for name, (ops")[0].split("import test_load  # noqa: F401\n")[1])
import Part, json, traceback
part = os.environ["PART"]
if part == "small":
    for case in ("stubs, b trimmed", "stubs, b trimmed, cutters=1", "straight row apart, b trimmed", "stubs, b cuts a plain board", "stubs, b cuts a plain board, cutters=1", "edge to edge, b trimmed", "straight row, no cut across it, b trimmed"):
        if os.environ.get('CASE', case) != case: continue
        ops, last = CASES[case]
        c1 = {"cutters": 1} if "cutters" in last else {}
        kb = box("q", 60, 110, 12, 20, 40, 30)
        thens = {"unique c": [dict(id="u", type="make_unique", targets=["c"])], "delete a": [dict(id="u", type="delete", targets=["a"])],
                 "unique b": [dict(id="u", type="make_unique", targets=["b"])], "delete a, c": [dict(id="u", type="delete", targets=["a", "c"])],
                 "hide a": [dict(id="u", type="hide", targets=["a"], hidden=True)]}
        if "stubs" in case:
            thens["tb trimmed"] = kb + [trim("t2", "q", "tb", **c1)]
        for n, more in thens.items():
            if os.environ.get('THEN', n) != n: continue
            print('## start', case, n, flush=True); s = Session(""); s.sync(ops + [last])
            v = lambda: {b: (round(s.model.world_shape(o).Volume), len(s.model.world_shape(o).Solids)) for b, o in s.model.bodies().items()}
            try:
                v0 = v(); s.sync(ops + [last] + more); v1 = v()
            except Exception:
                print("## RAISED", case, "|", n, traceback.format_exc().replace(chr(10), " / ")[-900:], flush=True); s.close(); continue
            bad = [x["message"] for x in s.status() if x["status"] != "ok"]
            print("##", "BAD" if bad else "ok ", case, "|", n, bad, "changed", {b: (v0[b], v1.get(b)) for b in v0 if v0[b] != v1.get(b)}, flush=True)
            s.close()
else:
    ops = json.load(open(os.environ["BUNDLE"])); ops = ops["ops"] if isinstance(ops, dict) else ops
    s = Session(""); s.sync(ops[:72])
    ids = ops[72]["targets"]; sh = lambda: {b: s.model.world_shape(s.model.body(b)).copy() for b in ids}
    was = sh(); tool = Part.makeCompound([was[b] for b in ids[:5]]); s.sync(ops[:73]); now = sh()
    print("##", s.status()[-1]["status"], {b[:3]: (round(was[b].cut(tool).Volume, 1), round(now[b].Volume, 1), len(now[b].Solids)) for b in ids}, flush=True)
    s.close()

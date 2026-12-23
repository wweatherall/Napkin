"""A copy hidden in a row on points that has a cut across it, with no board trimmed out of the row: its world shape."""
import os, sys
sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(here, "..", "..", "worker")]
import test_load  # noqa: F401
exec(open(os.path.join(here, "small.py")).read().split("for name, (ops")[0].split("import test_load  # noqa: F401\n")[1])
ops = (row(80) + across(90) + [trim("t", "k", "b")]                     # nothing across the row yet: it goes to points, b leaves
       + box("e", 380, -10, -5, 60, 300, 15) + [trim("t_e", "e", "a", "c")])
s = Session(""); s.sync(ops); say = lambda w: print("\n##", w, [x["message"] for x in s.status() if x["status"] != "ok"],
    {b: (s.model.board(o).kind, "empty" if (sh := s.model.world_shape(o)).isNull() else round(sh.Volume)) for b, o in s.model.bodies().items()}, flush=True)
say("shown"); s.sync(ops + [dict(id="u", type="hide", targets=["a"], hidden=True)]); say("a hidden"); s.close()

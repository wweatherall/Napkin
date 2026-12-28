"""What the worker does with a whole small bookshelf: grouped, ungrouped, copied, made unique, saved and reopened.
python3 tools/freecad_probe.py probes/H878-whole-shelf/groups.py"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")), "worker"))
from test_load import ball_on      # noqa: F401  FreeCAD's settings for a test
from session import Session
Z = [0, 0, 1]
def board(b, x, y, z, w, d, h):
    return [dict(id="r_" + b, type="rect", plane=dict(normal=Z, origin=[x, y, z]), size=[w, d]),
            dict(id="n_" + b, type="new_board", target=dict(rect="r_" + b), distance=h, body=b)]
SHELF = (board("side", 0, 0, 0, 20, 200, 700) + [dict(id="mir", type="mirror", targets=["side"], plane=dict(normal=[1, 0, 0], point=[300, 0, 0]),
          new_ids=["other"], group="pair")]
         + board("s1", 20, 0, 60, 560, 200, 20) + [dict(id="row", type="move", targets=["s1"], vector=[0, 0, 300], copy=True, count=2, new_ids=["s2", "s3"])]
         + board("back", 0, 200, 0, 600, 6, 700))
ALL = ["side", "other", "s1", "s2", "s3", "back"]
def tell(s, what):
    print("==", what, [(st["id"], st.get("message")) for st in s.status() if st["status"] != "ok"], flush=True)
    paths = s.level_paths()
    for b in s.export(tempfile.mkdtemp())[0]:
        print("  ", b["id"], "assembly", b["assembly"], b["assembly_kind"], "row", b["row"], "family", b["family"], [round(v) for v in b["world_bbox"]],
              [l["kind"] + ":" + l["id"] for l in paths[b["id"]]], flush=True)
s = Session(None)
s.sync(SHELF); tell(s, "shelf")
old = SHELF + [dict(id="g", type="make_assembly", targets=["s1", "s2", "s3", "back"], new_id="grp", name="Group 1")]
s.sync(old); tell(s, "group of four (main)")
whole = SHELF + [dict(id="g", type="make_assembly", targets=ALL, new_id="grp", name="Group 1")]
s.sync(whole); tell(s, "group of six")
apart = dict(id="u", type="ungroup", targets=ALL, apart=["grp"])
s.sync(whole + [apart]); tell(s, "ungrouped")
s.sync(whole + board("x", 700, 0, 0, 20, 20, 20) + [dict(id="g2", type="make_assembly", targets=[*ALL, "x"], new_id="outer"), apart]); tell(s, "inner of two ungrouped")
s.sync(whole + [dict(id="mv", type="move", targets=ALL, selection=True, vector=[0, 500, 0])]); tell(s, "group moved")
s.sync(whole + [dict(id="mv", type="move", targets=ALL, selection=True, vector=[0, 500, 0]), apart, dict(id="mv2", type="move", targets=["side", "other"], selection=True, vector=[0, -500, 0])]); tell(s, "moved, ungrouped, pair moved back")
two = board("p", 0, 0, 0, 20, 50, 20) + board("q", 30, 0, 0, 20, 50, 20) + [dict(id="g1", type="make_assembly", targets=["p", "q"], new_id="pq"),
    dict(id="r", type="move", targets=["p", "q"], selection=True, vector=[0, 100, 0], copy=True, count=2, groups=dict(pq=["pq1", "pq2"]), new_ids=["p1", "p2", "q1", "q2"])]
six = ["p", "q", "p1", "p2", "q1", "q2"]
s.sync(two); tell(s, "row of groups")
in_one = two + board("z", 200, 0, 0, 20, 20, 20) + [dict(id="g", type="make_assembly", targets=[*six, "z"], new_id="grp", name="Group 1")]
s.sync(in_one); tell(s, "row of groups in a group")
s.sync(in_one + [dict(id="mv", type="move", targets=[*six, "z"], selection=True, vector=[0, 0, 70])]); tell(s, "and moved")
s.sync(in_one + [dict(id="u", type="ungroup", targets=[*six, "z"], apart=["grp"])]); tell(s, "and ungrouped")
seven = [*six, "z"]
twin = dict(id="cp", type="move", targets=seven, selection=True, vector=[0, 0, 70], copy=True, groups=dict(grp="grp_c", pq="pq_c", pq1="pq1_c", pq2="pq2_c"), new_ids=[b + "_c" for b in seven])
s.sync(in_one + [twin]); tell(s, "and copied")
s.sync(in_one + [twin, dict(id="u", type="make_unique", targets=[b + "_c" for b in seven])]); tell(s, "and that copy made unique")
s.sync(SHELF + [dict(id="u", type="make_unique", targets=["side", "other", "s1", "s2", "s3"])]); tell(s, "linked ones unique at once")
new = {b: b + "_c" for b in ALL}
cp = SHELF + [dict(id="cp", type="move", targets=ALL, selection=True, vector=[900, 0, 0], copy=True, groups=dict(pair="pair2"), new_ids=[new[b] for b in ALL])]
s.sync(cp); tell(s, "copied")
s.sync(whole + [dict(cp[-1], groups=dict(pair="pair2", grp="grp2"))]); tell(s, "whole group copied")
s.sync(whole + [dict(cp[-1], groups=dict(pair="pair2", grp="grp2")), dict(id="u", type="make_unique", targets=[new[b] for b in ALL])]); tell(s, "whole group's copy unique")
s.sync(whole + [dict(id="u", type="make_unique", targets=ALL[:5])]); tell(s, "whole group itself unique")
s.sync(cp + [dict(id="u", type="make_unique", targets=[new[b] for b in ALL])]); tell(s, "copy made unique")
os._exit(0)

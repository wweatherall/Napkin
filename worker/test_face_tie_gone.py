"""A pull tied to another board's face, when that face is cut away (I26b, I40: "if the face disappears the length is
kept", and it never re-attaches elsewhere), H817. A tenon on the tall board's top: the pull is tied to the tenon's end;
a cut through the tenon from its side takes that face away, and the tall board's own top, 20 mm lower, faces the same way.

  freecadcmd worker/test_face_tie_gone.py        (TESTDIR=<folder> for its files)"""
import os
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_native_common import R, check
from session import Session

tmp = os.environ.get("TESTDIR")
if tmp is None:
    scratch = Path(__file__).resolve().parents[1] / "scratch"
    scratch.mkdir(exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="napkin-face-tie-gone-", dir=scratch)
    (Path(tmp) / ".metadata_never_index").touch()
os.makedirs(tmp, exist_ok=True)


def box(bid, origin, size, height):
    return [dict(id=bid + 'r', type='rect', plane=dict(normal=[0, 0, 1], origin=list(origin)), corner=[0, 0],
                 size=list(size)),
            dict(id=bid + 'p', type='new_board', target=dict(rect=bid + 'r'), distance=height, body=bid)]


def bad(sess):
    return [e for e in sess.status() if e['status'] != 'ok']


def near(a, b):
    return a is not None and abs(a - b) < 0.01


s = Session(os.path.join(tmp, 'face-tie-gone.FCStd'), fresh=True)
top = lambda b: s.model.world_shape(s.model.body(b)).BoundBox.ZMax
ops = box('src', (0, 0, 0), (200, 100), 18) + box('tall', (300, 0, 0), (40, 40), 60) + [
    # a tenon 20 high on the tall board's top (a Pad in its Body)
    dict(id='tr', type='rect', plane=dict(on=dict(body='tall', normal=[0, 0, 1], point=[310, 10, 60])), size=[20, 20]),
    dict(id='tp', type='push_pull', target=dict(rect='tr'), distance=20),
    # a pull off src's top tied to the tenon's end (z = 80)
    dict(id='pr', type='rect', plane=dict(on=dict(body='src', normal=[0, 0, 1], point=[50, 50, 18])), size=[40, 40]),
    dict(id='pp', type='push_pull', target=dict(rect='pr'), distance=62,
         to_face=dict(normal=[0, 0, 1], point=[320, 20, 80], body='tall'))]
s.sync(ops)
check('the pull ends on the tenon, 80 mm up', not bad(s) and near(top('src'), 80) and near(top('tall'), 80),
      (bad(s), top('src'), top('tall')))
# Cut the tenon off: the whole tenon from its side, through.
cut = [dict(id='cr', type='rect', plane=dict(on=dict(body='tall', normal=[1, 0, 0], point=[330, 10, 60])),
            size=[20, 20]),
       dict(id='cc', type='push_pull', target=dict(rect='cr'), distance=-20, through=True)]
s.sync(ops + cut)
gone = near(top('tall'), 60)
notes = [e.get('message', '') for e in s.status() if e.get('message')]
check('the tenon is cut away (fixture)', not bad(s) and gone, (bad(s), top('tall')))
check('the tied end keeps its length when its face is cut away (I26b, I40): still 80, not the board top at 60',
      gone and near(top('src'), 80), (top('src'), notes))
notes_before = notes
# The face moving is not the face going: the tenon made longer, then its whole end pushed out, carry the end along.
tenon = next(o for o in s.doc.Objects if getattr(o, 'SSOp', '') == 'tp')
longer = ops + [dict(id='e1', type='property_edit', body='tall', object=tenon.Name, property='Length', value='30 mm',
                     mode='value')]
s.sync(longer)
check('a longer tenon carries the tied end to 90', not bad(s) and near(top('tall'), 90) and near(top('src'), 90),
      (bad(s), top('tall'), top('src')))
pushed = longer + [dict(id='fp', type='push_pull', target=dict(face=dict(body='tall', normal=[0, 0, 1],
                                                                        point=[320, 20, 90])), distance=10)]
s.sync(pushed)
check("the tenon's whole end pushed out 10 carries the tied end to 100", not bad(s) and near(top('tall'), 100)
      and near(top('src'), 100), (bad(s), top('tall'), top('src')))
# A pull off part of the tied face leaves the end where it is.
part = longer + [dict(id='qr', type='rect', plane=dict(on=dict(body='tall', normal=[0, 0, 1], point=[312, 12, 90])),
                      size=[6, 6]),
                 dict(id='qp', type='push_pull', target=dict(rect='qr'), distance=15)]
s.sync(part)
check('a pull off part of the tied face leaves the end on it at 90', not bad(s) and near(top('tall'), 105)
      and near(top('src'), 90), (bad(s), top('tall'), top('src')))
s.sync(ops + cut)
check('the cut-away case says the end let go', any('let go' in n for n in notes_before), notes_before)
s.close()

print(f"FACE TIE GONE TESTS: {R[0]} passed, {R[1]} failed", flush=True)
sys.exit(1 if R[1] else 0)

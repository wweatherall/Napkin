"""Linked fields with several references (H625, T397, William 2026-12-17): one length cell holds several tape
references with ordinary maths between them, `TapeGap.Distance - TapeOffset.Distance / 2`. The main case is an inner
board whose width is the outer's inside width minus half a tape-measured offset: grow the outer box or the offset and
the inner board follows both, through undo, save and reopen. A deleted reference breaks only its own token (its last
value stays in its place), the other references stay live; a formula can't name another cell's reference; a typed
number or a tool's own value breaks every reference in the cell.

  freecadcmd worker/test_tape_formulas.py        (TESTDIR=<folder> for its files)"""
import os
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_native_common import R, check
from session import Session
from object_properties import inspect

tmp = os.environ.get("TESTDIR")
if tmp is None:
    scratch = Path(__file__).resolve().parents[1] / "scratch"
    scratch.mkdir(exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="napkin-tape-formulas-", dir=scratch)
    (Path(tmp) / ".metadata_never_index").touch()
os.makedirs(tmp, exist_ok=True)


def box(bid, origin, size, height):
    return [dict(id=bid + 'r', type='rect', plane=dict(normal=[0, 0, 1], origin=list(origin)), corner=[0, 0],
                 size=list(size)),
            dict(id=bid + 'p', type='new_board', target=dict(rect=bid + 'r'), distance=height, body=bid)]


def grow_x(bid, x, y, z, d, oid):
    return dict(id=oid, type='resize_stock', distance=d,
                target=dict(face=dict(body=bid, normal=[1, 0, 0], point=[x, y, z])))


def native(sess, bid, path):
    props = inspect(sess.model, bid, applied=sess.applied)
    for obj in props['objects']:
        for f in obj['fields']:
            if f['path'] == path:
                return obj['name'], f
    raise AssertionError(f'{bid} has no {path}')


def token(sess, bid, path, oid, a, b, name):
    """A tape reference for the cell: it measures, the cell's formula is not changed (mode token)."""
    obj, f = native(sess, bid, path)
    return dict(id=oid, type='property_edit', body=bid, object=obj, property=path, value='', mode='token', token=name,
                expected=dict(value=f['value'], expression=f['expression']), tape=dict(a=a, b=b))


def formula(sess, bid, path, oid, text):
    obj, f = native(sess, bid, path)
    return dict(id=oid, type='property_edit', body=bid, object=obj, property=path, value=text, mode='expression',
                expected=dict(value=f['value'], expression=f['expression']))


def typed(sess, bid, path, oid, text):
    obj, f = native(sess, bid, path)
    return dict(id=oid, type='property_edit', body=bid, object=obj, property=path, value=text, mode='value',
                expected=dict(value=f['value'], expression=f['expression']))


def size(sess, bid, axis):
    box_ = sess.model.world_shape(sess.model.body(bid)).BoundBox
    return (box_.XLength, box_.YLength, box_.ZLength)[axis]


def bad(sess):
    return [e for e in sess.status() if e['status'] != 'ok']


def near(a, b):
    return a is not None and abs(a - b) < 0.01


def refs(sess):
    return sorted(link.Name for link in sess.model.tape_links())


def cell(sess, bid='C'):
    return native(sess, bid, 'Constraints.Length')[1]['expression']


def broken(sess, bid):
    return [t for t in sess._broken_ties.get(bid, []) if t.get('kind') == 'tape']


# A and B: the outer pair, 100 mm apart (A's far corner x=200, B's near corner x=300). C: the inner board, 60 wide.
# F: a 20 mm rail whose two ends make the offset.
base = box('A', (0, 0, 0), (200, 100), 18) + box('B', (300, 0, 0), (40, 100), 18) + box('C', (0, 200, 0), (60, 80), 18) \
    + box('F', (0, 400, 0), (20, 100), 18)
GAP_A, GAP_B = dict(point=[200, 0, 18], body='A'), dict(point=[300, 0, 18], body='B')
OFF_A, OFF_B = dict(point=[0, 400, 18], body='F'), dict(point=[20, 400, 18], body='F')
TEXT = 'TapeGap.Distance - TapeOffset.Distance / 2'

# ---------- 1. the inner form: outer inside width minus half the offset, live ----------
s = Session(os.path.join(tmp, 'formula.FCStd'), fresh=True)
s.sync(base)
build = base + [token(s, 'C', 'Constraints.Length', 'k1', GAP_A, GAP_B, 'TapeGap'),
                token(s, 'C', 'Constraints.Length', 'k2', OFF_A, OFF_B, 'TapeOffset')]
s.sync(build)
check('token: two references, the cell is still a plain value (no formula yet)', not bad(s) and len(refs(s)) == 2
      and cell(s) in ('', None) and near(size(s, 'C', 0), 60), (bad(s), refs(s), cell(s), size(s, 'C', 0)))
ops = build + [formula(s, 'C', 'Constraints.Length', 'k3', TEXT)]
s.sync(ops)
check('formula: the inner board is 100 - 20/2 = 90 mm', not bad(s) and near(size(s, 'C', 0), 90),
      (bad(s), size(s, 'C', 0)))
check('formula: the cell is one native expression over both references', 'TapeGap.Distance' in cell(s)
      and 'TapeOffset.Distance' in cell(s) and len(refs(s)) == 2, (cell(s), refs(s)))
check('formula: each reference is reported as a live tie', sorted(t['id'].split(':')[-1] for t in s.model.wire_ties() if t['kind'] == 'tape')
      == refs(s), s.model.wire_ties())
summary = [c for c in s.model.tape_summary(list(s.model.doc.Objects)) if c['property'] == 'Constraints.Length']
check('formula: each reference reports its two ends for the window to light (H626)', len(summary) == 2
      and all(len(c['ends']) == 2 and len(c['ends'][0]) == 3 for c in summary), summary)
grown = ops + [grow_x('A', 200, 50, 9, 20, 'g1')]
s.sync(grown)
check('formula: growing the outer box moves the inner board (gap 80 - 10 = 70)', not bad(s)
      and near(size(s, 'C', 0), 70), (bad(s), size(s, 'C', 0)))
both = grown + [grow_x('F', 20, 450, 9, 10, 'gF')]
s.sync(both)
check('formula: growing the offset too (gap 80 - 30/2 = 65)', not bad(s) and near(size(s, 'C', 0), 65),
      (bad(s), size(s, 'C', 0)))
s.sync(grown)
check('formula: undo takes the offset growth back (70)', near(size(s, 'C', 0), 70), size(s, 'C', 0))
untied = grown + [dict(id='ut', type='untie', body='C', tie='tape:C:TapeOffset')]
s.sync(untied)
check('formula: Untie takes one reference off, the board stays 70 and the other tape stays live (H825)', not bad(s)
      and near(size(s, 'C', 0), 70) and refs(s) == ['TapeGap'] and 'TapeGap.Distance' in cell(s)
      and 'TapeOffset' not in cell(s), (bad(s), size(s, 'C', 0), refs(s), cell(s)))
s.sync(untied + [grow_x('F', 20, 450, 9, 10, 'gF'), grow_x('A', 220, 50, 9, 10, 'g2')])
check('formula: after that the untied tape does nothing and the other still moves it (gap 70 - 10 = 60)', not bad(s)
      and near(size(s, 'C', 0), 60), (bad(s), size(s, 'C', 0)))
s.sync(both)
check('formula: redo follows both again (65)', near(size(s, 'C', 0), 65), size(s, 'C', 0))
expected = round(size(s, 'C', 0), 4)
f = Session(os.path.join(tmp, 'formula-fresh.FCStd'), fresh=True)
f.sync(both)
check('formula: incremental result equals a fresh build', round(size(f, 'C', 0), 4) == expected,
      (size(f, 'C', 0), expected))
f.close()

# ---------- 2. saved and reopened: both references and the formula survive ----------
s.save()
path = s.path
s.close()
s = Session(path)
check('reopen: both references and the formula are there', not bad(s) and len(refs(s)) == 2
      and 'TapeOffset.Distance' in cell(s) and near(size(s, 'C', 0), 65), (bad(s), refs(s), cell(s), size(s, 'C', 0)))
s.sync(both + [grow_x('A', 220, 50, 9, 10, 'g2')])
check('reopen: still follows the outer box (gap 70 - 15 = 55)', not bad(s) and near(size(s, 'C', 0), 55),
      (bad(s), size(s, 'C', 0)))
s.close()

# ---------- 3. a deleted reference breaks only its own token ----------
s = Session(path)
s.sync(both + [dict(id='d1', type='delete', targets=['F'])])
check('break: the offset board is gone; its token keeps its last value (gap 80 - 30/2 = 65)', not bad(s)
      and near(size(s, 'C', 0), 65) and refs(s) == ['TapeGap'], (bad(s), size(s, 'C', 0), refs(s)))
check('break: the window is told the offset crumbles (one tape tie)', len(broken(s, 'C')) == 1, s._broken_ties)
check('break: the other reference stays live and the formula still names it', 'TapeGap.Distance' in cell(s)
      and 'TapeOffset' not in cell(s), cell(s))
gone = both + [dict(id='d1', type='delete', targets=['F'])]
s.sync(gone + [grow_x('A', 220, 50, 9, 10, 'g3')])
check('break: the live outer reference still moves the inner board (gap 70 - 15 = 55)', not bad(s)
      and near(size(s, 'C', 0), 55), (bad(s), size(s, 'C', 0)))
s.sync(both)
check('break: undo brings the offset back as a live reference (65, both named)', 'TapeOffset.Distance' in cell(s)
      and len(refs(s)) == 2 and near(size(s, 'C', 0), 65), (cell(s), refs(s), size(s, 'C', 0)))
s.close()

# ---------- 4. refusals: a formula can't name another cell's reference; units stay lengths ----------
s = Session(os.path.join(tmp, 'formula-refusals.FCStd'), fresh=True)
s.sync(base)
ref_ops = base + [token(s, 'C', 'Constraints.Length', 'r1', GAP_A, GAP_B, 'TapeGap'),
                  token(s, 'C', 'Constraints.Length', 'r2', OFF_A, OFF_B, 'TapeOffset')]
s.sync(ref_ops + [formula(s, 'C', 'Constraints.Length', 'r3', TEXT)])
check('refusal setup: the formula holds', not bad(s) and near(size(s, 'C', 0), 90), (bad(s), size(s, 'C', 0)))
s.sync(ref_ops + [formula(s, 'A', 'Constraints.Width', 'r4', 'TapeOffset.Distance')])
check('refusal: another cell cannot name a reference that is not its own', bad(s)
      and 'fills only the cell' in str(bad(s)), bad(s))
s.sync(ref_ops + [formula(s, 'C', 'Constraints.Length', 'r5', 'TapeGap.Distance * TapeOffset.Distance')])
check('refusal: a formula that works out to an area is refused, the references kept', bad(s)
      and 'area' in str(bad(s)) and len(refs(s)) == 2, (bad(s), refs(s)))
s.close()

# ---------- 5. a formula that drops a reference drops it; a typed number or a tool breaks every reference ----------
# Each later edit is built from the state the earlier ones left (its expected form), as Properties sends it.
s = Session(os.path.join(tmp, 'formula-drop.FCStd'), fresh=True)
s.sync(base)
ops = base + [token(s, 'C', 'Constraints.Length', 'x1', GAP_A, GAP_B, 'TapeGap'),
              token(s, 'C', 'Constraints.Length', 'x2', OFF_A, OFF_B, 'TapeOffset')]
x3 = formula(s, 'C', 'Constraints.Length', 'x3', TEXT)
s.sync(ops + [x3])
s.sync(ops + [x3, formula(s, 'C', 'Constraints.Length', 'x4', 'TapeGap.Distance')])
check('drop: a formula that no longer names the offset drops that reference', not bad(s) and refs(s) == ['TapeGap']
      and near(size(s, 'C', 0), 100), (bad(s), refs(s), size(s, 'C', 0)))
s.close()

s = Session(os.path.join(tmp, 'formula-typed.FCStd'), fresh=True)
s.sync(base)
ops = base + [token(s, 'C', 'Constraints.Length', 'y1', GAP_A, GAP_B, 'TapeGap'),
              token(s, 'C', 'Constraints.Length', 'y2', OFF_A, OFF_B, 'TapeOffset')]
y3 = formula(s, 'C', 'Constraints.Length', 'y3', TEXT)
s.sync(ops + [y3])
s.sync(ops + [y3, typed(s, 'C', 'Constraints.Length', 'y4', '75 mm')])
check('typed: a plain number breaks every reference of the cell', not bad(s) and refs(s) == []
      and near(size(s, 'C', 0), 75) and cell(s) in ('', None), (bad(s), refs(s), cell(s), size(s, 'C', 0)))
s.sync(ops + [y3, grow_x('C', 90, 240, 9, 25, 'pz')])
check('pull: a tool that sets the value itself breaks every reference of the cell', not bad(s) and refs(s) == []
      and near(size(s, 'C', 0), 115), (bad(s), refs(s), size(s, 'C', 0)))
s.close()

# ---------- 6. a face as a reference (H628): the outer box's inside face, the offset as a tape ----------
def face_token(sess, bid, path, oid, face, name):
    obj, f = native(sess, bid, path)
    return dict(id=oid, type='property_edit', body=bid, object=obj, property=path, value='', mode='token', token=name,
                expected=dict(value=f['value'], expression=f['expression']), face=face)


# O: the outer box (x 0..200); D: the inner board (x 50..110); the face is O's far inside face at x = 200.
fbase = box('O', (0, 600, 0), (200, 100), 18) + box('D', (50, 600, 0), (60, 80), 18) + box('G', (0, 800, 0), (20, 100), 18)
FACE = dict(point=[200, 650, 9], normal=[1, 0, 0], body='O')
s = Session(os.path.join(tmp, 'face.FCStd'), fresh=True)
s.sync(fbase)
fops = fbase + [face_token(s, 'D', 'Constraints.Length', 'f1', FACE, 'FaceEnd'),
                token(s, 'D', 'Constraints.Length', 'f2', dict(point=[0, 800, 18], body='G'),
                      dict(point=[20, 800, 18], body='G'), 'FaceOff')]
s.sync(fops)
fops.append(formula(s, 'D', 'Constraints.Length', 'f3', 'FaceEnd.Distance - FaceOff.Distance / 2'))
s.sync(fops)
check('face: from the inner board\'s near face to the outer inside face, minus half the offset (150 - 10)',
      not bad(s) and near(size(s, 'D', 0), 140), (bad(s), size(s, 'D', 0)))
lit = [c for c in s.model.tape_summary(list(s.model.doc.Objects)) if c.get('face_lit')]
check('face: the cell reports the lit face, its point and normal (only the face reference)', len(lit) == 1
      and lit[0]['face_lit']['normal'] == [1.0, 0.0, 0.0] and lit[0]['face_lit']['point'][0] == 200, lit)
fops.append(grow_x('O', 200, 650, 9, 20, 'fg'))
s.sync(fops)
check('face: growing the outer box moves the inner board (170 - 10 = 160)', not bad(s) and near(size(s, 'D', 0), 160),
      (bad(s), size(s, 'D', 0)))
s.close()

s = Session(os.path.join(tmp, 'face-refuse.FCStd'), fresh=True)
s.sync(fbase)
s.sync(fbase + [face_token(s, 'D', 'Constraints.Length', 'r1', dict(point=[100, 650, 18], normal=[0, 0, 1], body='O'), 'FaceTop')])
check('face: a face that is not square to the size is refused, naming why', any('square' in str(e) for e in s.status()),
      s.status())
check('face: a refused face leaves no reference behind', refs(s) == [], refs(s))
s.close()

# A board whose position follows its own size grows toward -X (H749): a face reference starts at the end that stays.
s = Session(os.path.join(tmp, 'face-back.FCStd'), fresh=True)
s.sync(fbase)
bops = fbase + [formula(s, 'D', 'Placement.Base.x', 'b1', '500 mm - Sketch001.Constraints.Length')]
s.sync(bops)
bops.append(face_token(s, 'D', 'Constraints.Length', 'b2', FACE, 'FaceBack'))
s.sync(bops)
bops.append(formula(s, 'D', 'Constraints.Length', 'b3', 'FaceBack.Distance / 2'))
s.sync(bops)
box_d = s.model.bodies()['D'].Shape.BoundBox
check('face: a size growing toward -X measures from the far end (500 - 200) / 2, which stays',
      not bad(s) and near(box_d.XLength, 150) and near(box_d.XMax, 500), (bad(s), s.status()[-3:], box_d))
s.close()

print(f"TAPE FORMULA TESTS: {R[0]} passed, {R[1]} failed", flush=True)
sys.exit(1 if R[1] else 0)

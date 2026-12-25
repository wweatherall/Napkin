"""Tape links (William, 2026-12-17): click a cell in Properties, click the tape measure, measure; the reading goes into
the cell as a live value. Each end is its board's placement plus offsets from the board's sizes, so the value follows
when either board moves or resizes; ÷2 halves it; a plain number or a deleted end board breaks it (William's rule).

  freecadcmd worker/test_tape_links.py        (TESTDIR=<folder> for its files)"""
import os
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_native_common import R, check
from session import Session
from object_properties import inspect
from op_contracts import validate

tmp = os.environ.get("TESTDIR")
if tmp is None:
    scratch = Path(__file__).resolve().parents[1] / "scratch"
    scratch.mkdir(exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="napkin-tape-links-", dir=scratch)
    (Path(tmp) / ".metadata_never_index").touch()
os.makedirs(tmp, exist_ok=True)


def box(bid, origin, size, height):
    return [dict(id=bid + 'r', type='rect', plane=dict(normal=[0, 0, 1], origin=list(origin)), corner=[0, 0],
                 size=list(size)),
            dict(id=bid + 'p', type='new_board', target=dict(rect=bid + 'r'), distance=height, body=bid)]


def grow_x(bid, x, y, z, d, oid):
    return dict(id=oid, type='resize_stock', distance=d,
                target=dict(face=dict(body=bid, normal=[1, 0, 0], point=[x, y, z])))


def move(bid, delta, oid):
    return dict(id=oid, type='move', targets=[bid], vector=list(delta))


def native(sess, bid, path):
    """(object name, field) of the board's native property `path` as Properties lists it."""
    props = inspect(sess.model, bid, applied=sess.applied)
    for obj in props['objects']:
        for f in obj['fields']:
            if f['path'] == path:
                return obj['name'], f
    raise AssertionError(f'{bid} has no {path}')


def tape_edit(sess, bid, path, oid, a, b, along=None, factor=None, along_body=None):
    name, f = native(sess, bid, path)
    tape = dict(a=a, b=b)
    if along is not None:
        tape['along'] = along
    if along_body is not None:
        tape['along_body'] = along_body
    if factor is not None:
        tape['factor'] = factor
    return dict(id=oid, type='property_edit', body=bid, object=name, property=path, value='', mode='value',
                expected=dict(value=f['value'], expression=f['expression']), tape=tape)


def typed(sess, bid, path, oid, text):
    name, f = native(sess, bid, path)
    return dict(id=oid, type='property_edit', body=bid, object=name, property=path, value=text, mode='value',
                expected=dict(value=f['value'], expression=f['expression']))


def size(sess, bid, axis):
    box_ = sess.model.world_shape(sess.model.body(bid)).BoundBox
    return (box_.XLength, box_.YLength, box_.ZLength)[axis]


def xmin(sess, bid):
    return sess.model.world_shape(sess.model.body(bid)).BoundBox.XMin


def bad(sess):
    return [e for e in sess.status() if e['status'] != 'ok']


def near(a, b):
    return a is not None and abs(a - b) < 0.01


def links(sess):
    return sess.model.tape_links()


def broken(sess, bid):
    return [t for t in sess._broken_ties.get(bid, []) if t.get('kind') == 'tape']


# A and B are two sides with a 100 mm gap between them (x 200..300); C is a shelf to fit the gap.
base = box('A', (0, 0, 0), (200, 100), 18) + box('B', (300, 0, 0), (40, 100), 18) + box('C', (0, 200, 0), (60, 80), 18)
gap = (dict(point=[200, 0, 18], body='A'), dict(point=[300, 0, 18], body='B'))   # A's far corner to B's near corner

# ---------- 1. a size cell takes the tape's reading, live ----------
s = Session(os.path.join(tmp, 'tape.FCStd'), fresh=True)
s.sync(base)
check('contract: a tape property_edit is a valid op', validate(tape_edit(s, 'C', 'Constraints.Length', 't0', *gap)) is None,
      validate(tape_edit(s, 'C', 'Constraints.Length', 't0', *gap)))
check('contract: a tape end needs a point', validate(dict(tape_edit(s, 'C', 'Constraints.Length', 't0', *gap),
                                                          tape=dict(a=dict(body='A'), b=gap[1]))) is not None)
ops = base + [tape_edit(s, 'C', 'Constraints.Length', 't1', *gap)]
s.sync(ops)
check('tape: the shelf takes the 100 mm gap', not bad(s) and near(size(s, 'C', 0), 100), (bad(s), size(s, 'C', 0)))
check('tape: one link, an expression on the cell', len(links(s)) == 1
      and 'TapeLink' in native(s, 'C', 'Constraints.Length')[1]['expression'], native(s, 'C', 'Constraints.Length'))
ties = [t for t in s.model.wire_ties() if t['kind'] == 'tape']
check('tape: reported as a live tie on the shelf', [(t['kind'], t['board']) for t in ties] == [('tape', 'C')], ties)
ops_moved = ops + [move('B', (30, 0, 0), 'm1')]
s.sync(ops_moved)
check('tape: follows B moving away', not bad(s) and near(size(s, 'C', 0), 130), (bad(s), size(s, 'C', 0)))
ops_grown = ops_moved + [grow_x('A', 200, 50, 9, 20, 'g1')]
s.sync(ops_grown)
check('tape: follows A growing toward B (its corner stays its far corner)', not bad(s) and near(size(s, 'C', 0), 110),
      (bad(s), size(s, 'C', 0)))
how, _ = s.sync(ops)
check('tape: undo takes it back to 100', how.startswith('undid') and near(size(s, 'C', 0), 100), (how, size(s, 'C', 0)))
s.sync(ops_grown)
check('tape: redo follows again', near(size(s, 'C', 0), 110), size(s, 'C', 0))
expected = round(size(s, 'C', 0), 4)
f = Session(os.path.join(tmp, 'tape-fresh.FCStd'), fresh=True)
f.sync(ops_grown)
check('tape: incremental result equals a fresh build', round(size(f, 'C', 0), 4) == expected, (size(f, 'C', 0), expected))
f.close()

# ---------- 2. the cell in Properties: a linked cell, ÷2, a plain number ----------
field = next(fl for sec in inspect(s.model, 'C', applied=s.applied)['summary']['values'] for fl in sec['fields']
             if fl.get('link'))
check('panel: the size is a linked tape cell', field['link']['kind'] == 'tape' and field['calculated']
      and field['source'].startswith('= A to B'), field)
summary = inspect(s.model, 'C', applied=s.applied)['summary']
check('panel: summary lists the tape link for the size fields',
      [(t['property'], t['label']) for t in summary.get('tape_links', [])] == [('Constraints.Length', 'A to B')],
      summary.get('tape_links'))
halved = ops_grown + [typed(s, 'C', 'Constraints.Length', 'h1', '÷2')]
s.sync(halved)
check('share: ÷2 makes it half the gap', not bad(s) and near(size(s, 'C', 0), 55), (bad(s), size(s, 'C', 0)))
moved_again = halved + [move('B', (-10, 0, 0), 'm2')]
s.sync(moved_again)
check('share: half follows the gap', near(size(s, 'C', 0), 50), size(s, 'C', 0))
twice = moved_again + [typed(s, 'C', 'Constraints.Length', 'h2', '/0.5')]
s.sync(twice)
check('share: /0.5 is twice the gap', not bad(s) and near(size(s, 'C', 0), 200), (bad(s), size(s, 'C', 0)))
s.sync(twice + [typed(s, 'C', 'Constraints.Length', 'h3', '/0')])
check('share: /0 is refused', bad(s) and near(size(s, 'C', 0), 200), (bad(s), size(s, 'C', 0)))
s.sync(twice + [typed(s, 'C', 'Constraints.Length', 'h4', '/-2')])
check('share: a negative share of a size is refused, the size stays', bad(s) and near(size(s, 'C', 0), 200),
      (bad(s), size(s, 'C', 0)))
s.sync(twice)
plain = twice + [typed(s, 'C', 'Constraints.Length', 'p1', '75 mm')]
s.sync(plain)
check('break: a plain number unlinks it', not bad(s) and near(size(s, 'C', 0), 75) and not links(s)
      and native(s, 'C', 'Constraints.Length')[1]['expression'] == '', (bad(s), size(s, 'C', 0), links(s)))
check('break: the window is told to crumble it', len(broken(s, 'C')) == 1, s._broken_ties)
s.sync(plain + [move('B', (50, 0, 0), 'm3')])
check('break: no longer follows', near(size(s, 'C', 0), 75), size(s, 'C', 0))

# ---------- 3. deleting an end board breaks the link, keeping the number ----------
s.sync(ops_grown)
deleted = ops_grown + [dict(id='d1', type='delete', targets=['B'])]
s.sync(deleted)
check('delete: the size keeps its last value', not bad(s) and near(size(s, 'C', 0), 110) and not links(s),
      (bad(s), size(s, 'C', 0), links(s)))
check('delete: the window is told to crumble it', len(broken(s, 'C')) == 1, s._broken_ties)
s.sync(ops_grown)
check('delete: undo brings the link back', len(links(s)) == 1 and near(size(s, 'C', 0), 110), links(s))

# ---------- 4. saved and reopened, it still follows ----------
s.save()
path = s.path
s.close()
s = Session(path)
s.sync(ops_grown + [move('B', (5, 0, 0), 'm4')])
check('reopen: still linked and following', not bad(s) and near(size(s, 'C', 0), 115), (bad(s), size(s, 'C', 0)))
s.close()

# ---------- 5. loops, a position, an edge's parallel distance, a point between ----------
s = Session(os.path.join(tmp, 'tape-more.FCStd'), fresh=True)
s.sync(base)
own = dict(point=[0, 200, 18], body='C'), dict(point=[60, 200, 18], body='C')
s.sync(base + [tape_edit(s, 'C', 'Constraints.Length', 'l1', *own)])
check('loop: measuring the board it sets is refused', bad(s) and 'loop' in str(bad(s)), bad(s))
s.sync(base)
first = base + [tape_edit(s, 'C', 'Constraints.Length', 'l2', *gap)]
s.sync(first)
back = dict(point=[0, 200, 0], body='C'), dict(point=[60, 200, 0], body='C')
s.sync(first + [tape_edit(s, 'A', 'Constraints.Width', 'l3', *back)])
check('loop: a link that reads a board which follows it is refused', bad(s) and 'already follows' in str(bad(s)), bad(s))
s.sync(base)
pos = base + [tape_edit(s, 'C', 'Placement.Base.x', 'x1', dict(point=[0, 0, 0]), *gap[1:], along=[1, 0, 0])]
s.sync(pos)
check('position: C goes to B\'s near side', not bad(s) and near(xmin(s, 'C'), 300), (bad(s), xmin(s, 'C')))
s.sync(pos + [move('B', (25, 0, 0), 'm5')])
check('position: and follows B', near(xmin(s, 'C'), 325), xmin(s, 'C'))
s.sync(base)
# an edge: the parallel distance across x from A's far edge, to a point on B sitting 40 mm further along y
edge = base + [tape_edit(s, 'C', 'Constraints.Length', 'e1', dict(point=[200, 10, 18], body='A'),
                         dict(point=[300, 50, 18], body='B'), along=[1, 0, 0])]
s.sync(edge)
check('edge: the parallel distance, not the slant', not bad(s) and near(size(s, 'C', 0), 100), (bad(s), size(s, 'C', 0)))
s.sync(edge + [move('B', (0, 70, 0), 'm6')])
check('edge: sliding B along the edge changes nothing', near(size(s, 'C', 0), 100), size(s, 'C', 0))
s.sync(base)
mid = base + [tape_edit(s, 'C', 'Constraints.Width', 'w1', dict(point=[100, 0, 18], body='A'),
                        dict(point=[137, 0, 18], body='A'), along=[1, 0, 0])]
s.sync(mid)
check('ends: A\'s middle to a point 37 mm on', not bad(s) and near(size(s, 'C', 1), 37), (bad(s), size(s, 'C', 1)))
s.sync(mid + [grow_x('A', 200, 50, 9, 100, 'g2')])
check('ends: the middle moves with A\'s size, the point off a side keeps its mm', near(size(s, 'C', 1), 13),
      size(s, 'C', 1))
s.sync(base)
zero = base + [tape_edit(s, 'C', 'Constraints.Length', 'z1', dict(point=[200, 0, 18], body='A'),
                         dict(point=[200, 0, 0], body='A'), along=[1, 0, 0])]
s.sync(zero)
check('zero: a reading of 0 for a size is refused', bad(s), bad(s))
s.close()

# ---------- 6. challenger round 1: turned boards, chains, other tools on a linked value, unknown ends ----------
s = Session(os.path.join(tmp, 'tape-round1.FCStd'), fresh=True)
s.sync(base)
along_a = base + [tape_edit(s, 'C', 'Constraints.Length', 'r0', dict(point=[0, 0, 18], body='A'),
                            dict(point=[200, 0, 18], body='A'), along=[1, 0, 0], along_body='A')]
s.sync(along_a)
for angle in (90, 30):
    s.sync(along_a + [dict(id=f'rot{angle}', type='rotate', targets=['A'], centre=[0, 0, 0], axis=[0, 0, 1],
                           angle=angle)])
    check(f'turned: an edge reading turns with its board ({angle} degrees)', not bad(s) and near(size(s, 'C', 0), 200),
          (bad(s), size(s, 'C', 0)))
s.close()
s = Session(os.path.join(tmp, 'tape-chain.FCStd'), fresh=True)
names = [f'K{i}' for i in range(6)]
chain = [op for i, b in enumerate(names) for op in box(b, (0, 100 * i, 0), (100, 50), 18)]
s.sync(chain)
for i in range(1, len(names)):
    chain.append(tape_edit(s, names[i], 'Constraints.Length', 'L' + names[i], dict(point=[0, 100 * (i - 1), 18], body=names[i - 1]),
                           dict(point=[100, 100 * (i - 1), 18], body=names[i - 1]), along=[1, 0, 0]))
    s.sync(chain)
s.sync(chain + [grow_x('K0', 100, 25, 9, 20, 'gk')])
check('chain: five links in a row all follow the first board', not bad(s)
      and all(near(size(s, b, 0), 120) for b in names), (bad(s), [size(s, b, 0) for b in names]))
s.close()
s = Session(os.path.join(tmp, 'tape-tools.FCStd'), fresh=True)
s.sync(base)
linked = base + [tape_edit(s, 'C', 'Constraints.Length', 'k1', *gap)]
s.sync(linked)
pulled = linked + [grow_x('C', 100, 240, 9, 25, 'gC')]
s.sync(pulled)
check('pull: pulling a tape-linked end sets the pull\'s size and breaks the link', not bad(s) and near(size(s, 'C', 0), 125)
      and not links(s) and native(s, 'C', 'Constraints.Length')[1]['expression'] == '',
      (bad(s), size(s, 'C', 0), links(s)))
check('pull: the window is told to crumble it', len(broken(s, 'C')) == 1, s._broken_ties)
s.sync(pulled + [move('B', (10, 0, 0), 'mb')])
check('pull: then no longer follows', near(size(s, 'C', 0), 125), size(s, 'C', 0))
s.sync(linked + [move('C', (0, 30, 0), 'mc')])
check('move: moving the linked board itself keeps its length link', not bad(s) and len(links(s)) == 1
      and near(size(s, 'C', 0), 100), (bad(s), links(s)))
s.sync(base)
placed = base + [tape_edit(s, 'C', 'Placement.Base.x', 'x2', dict(point=[0, 0, 0]), gap[1], along=[1, 0, 0])]
s.sync(placed)
s.sync(placed + [move('C', (40, 0, 0), 'mx')])
check('move: moving a position-linked board along it moves it and breaks the link', not bad(s)
      and near(xmin(s, 'C'), 340) and not links(s), (bad(s), xmin(s, 'C'), links(s)))
s.sync(placed + [move('C', (0, 40, 0), 'my')])
check('move: moving it across keeps the link', not bad(s) and near(xmin(s, 'C'), 300) and len(links(s)) == 1,
      (bad(s), xmin(s, 'C'), links(s)))
s.sync(base + [tape_edit(s, 'C', 'Constraints.Length', 'u1', dict(point=[200, 0, 18], body='Nope'), gap[1])])
check('unknown: a tape end on a board that isn\'t there is refused', bad(s) and not links(s), bad(s))
s.close()

# ---------- 7. units (William, 2026-12-17): a tape value is a length and stays one ----------
s = Session(os.path.join(tmp, 'tape-units.FCStd'), fresh=True)
s.sync(base)
linked = base + [tape_edit(s, 'C', 'Constraints.Length', 'n1', *gap)]
s.sync(linked)
link_name = links(s)[0].Name


def expression(sess, bid, path, oid, text):
    name, f = native(sess, bid, path)
    return dict(id=oid, type='property_edit', body=bid, object=name, property=path, value=text, mode='expression',
                expected=dict(value=f['value'], expression=f['expression']))


for text, what in ((f'{link_name}.Distance * {link_name}.Distance', 'area'), ('100 mm^2', 'area'),
                   ('2 mm * 3 mm * 4 mm', 'volume')):
    s.sync(linked + [expression(s, 'C', 'Constraints.Length', 'n2', text)])
    check(f'units: an expression that works out to an {what} is refused, the link kept ({text})',
          bad(s) and what in str(bad(s)) and len(links(s)) == 1 and near(size(s, 'C', 0), 100),
          (bad(s), links(s), size(s, 'C', 0)))
for text in ('÷2 mm', '/2 mm', '* 2 mm', '/ (2 mm)'):
    s.sync(linked + [typed(s, 'C', 'Constraints.Length', 'n3', text)])
    check(f'units: a share with a unit is refused, the link kept ({text})', bad(s) and len(links(s)) == 1
          and near(size(s, 'C', 0), 100), (bad(s), links(s), size(s, 'C', 0)))
s.sync(linked)
try:
    angle_op = tape_edit(s, 'C', 'Placement.Rotation.Angle', 'n4', *gap)
except AssertionError:
    angle_op = None
if angle_op is not None:
    s.sync(linked + [angle_op])
    check('units: the tape into an angle is refused', bad(s) and 'length' in str(bad(s)), bad(s))
s.sync(linked + [dict(tape_edit(s, 'C', 'Constraints.Width', 'n5', *gap), mode='expression')])
check('units: the tape into an expression is refused (it gives a length, not a formula)', bad(s), bad(s))
s.close()

# ---------- 8. challenger round 2: split boards, carried boards, axis locks, face ties after tapes ----------
s = Session(os.path.join(tmp, 'tape-round2.FCStd'), fresh=True)
s.sync(base)
linked = base + [tape_edit(s, 'C', 'Constraints.Length', 'q1', *gap)]
s.sync(linked)
unique = linked + [dict(id='cp', type='move', targets=['C'], vector=[0, 150, 0], copy=True, new_ids=['C2']),
                   dict(id='u1', type='make_unique', targets=['C'])]
s.sync(unique + [move('B', (30, 0, 0), 'qb')])
check('make unique: the link stays with C, its copy keeps its number', not bad(s) and near(size(s, 'C', 0), 130)
      and near(size(s, 'C2', 0), 100), (bad(s), size(s, 'C', 0), size(s, 'C2', 0)))
check('make unique: Properties shows it on C only',
      len(inspect(s.model, 'C', applied=s.applied)['summary'].get('tape_links', [])) == 1
      and not inspect(s.model, 'C2', applied=s.applied)['summary'].get('tape_links', []), links(s))
s.sync(base)
placed = base + [tape_edit(s, 'C', 'Placement.Base.x', 'q2', dict(point=[0, 0, 0]), gap[1], along=[1, 0, 0])]
s.sync(placed)
s.sync(placed + [dict(id='q3', type='move', targets=['B', 'C'], vector=[50, 0, 0])])
check('carried: moving C with the board it measures keeps the link', not bad(s) and near(xmin(s, 'C'), 350)
      and len(links(s)) == 1, (bad(s), xmin(s, 'C'), links(s)))
s.sync(placed + [dict(id='q4', type='rotate', targets=['B'], centre=[300, 0, 0], axis=[0, 0, 1], angle=90)])
check('axis lock: a world-x reading stays world x when B turns about its corner', not bad(s)
      and near(xmin(s, 'C'), 300), (bad(s), xmin(s, 'C')))
s.close()
s = Session(os.path.join(tmp, 'tape-tie.FCStd'), fresh=True)
tied = box('src', (0, 0, 0), (200, 100), 18) + box('tall', (300, 0, 0), (40, 40), 60) + box('D', (0, 600, 0), (80, 50), 18) \
    + [dict(id='pr', type='rect', plane=dict(on=dict(body='src', normal=[0, 0, 1], point=[50, 50, 18])), size=[40, 40]),
       dict(id='pp', type='push_pull', target=dict(rect='pr'), distance=42,
            to_face=dict(normal=[0, 0, 1], point=[320, 20, 60], body='tall')),
       dict(id='h1', type='hole', face=dict(body='tall', normal=[0, 0, 1], point=[320, 20, 60]), center=[320, 20, 60],
            diameter=8)]
s.sync(tied)
tied += [tape_edit(s, 'tall', 'Length', 'tl', dict(point=[0, 600, 18], body='D'), dict(point=[80, 600, 18], body='D'),
                   along=[1, 0, 0])]
s.sync(tied + [grow_x('D', 80, 625, 9, 20, 'gD')])
top = lambda b: s.model.world_shape(s.model.body(b)).BoundBox.ZMax
check('face tie after a tape: the tied end follows in the same op', not bad(s) and near(top('tall'), 100)
      and near(top('src'), 100), (bad(s), top('tall'), top('src')))
s.close()
# H817 7: a tape moves a board a fit follows: the fit follows in the same op, not at the next action
s = Session(os.path.join(tmp, 'tape-fit.FCStd'), fresh=True)
chain = box('T', (300, 0, 0), (40, 40), 60) + box('S', (500, 0, 0), (200, 40), 18) + box('D', (0, 600, 0), (80, 50), 18) \
    + [dict(id='f1', type='fit', body='S', axis=0, target_body='T', face=dict(normal=[1, 0, 0], point=[340, 20, 30]),
            fit_mode=0, reverse=True)]
s.sync(chain)
chain += [tape_edit(s, 'T', 'Constraints.Length', 'tt', dict(point=[0, 600, 18], body='D'), dict(point=[80, 600, 18], body='D'),
                    along=[1, 0, 0])]
s.sync(chain)
s_left = lambda: xmin(s, 'S')
t_right = lambda: s.model.world_shape(s.model.body('T')).BoundBox.XMax
check('a fit to a tape-linked board: the fit meets it (fixture)', not bad(s) and near(t_right(), 380) and near(s_left(), 380),
      (bad(s), t_right(), s_left()))
s.sync(chain + [grow_x('D', 80, 625, 9, 20, 'gT')])
check('a tape moves the board a fit follows: the fit follows in the same op', not bad(s) and near(t_right(), 400)
      and near(s_left(), 400), (bad(s), t_right(), s_left()))
# ... and on a target that isn't plain stock (a hole in it), where Napkin moves the fit's end itself
holed = chain + [dict(id='th', type='hole', face=dict(body='T', normal=[0, 0, 1], point=[320, 20, 60]), center=[320, 20, 60],
                      diameter=8)]
s.sync(holed)
check('a fit to a holed tape-linked board meets it (fixture)', not bad(s) and near(t_right(), 380) and near(s_left(), 380),
      (bad(s), t_right(), s_left()))
s.sync(holed + [grow_x('D', 80, 625, 9, 20, 'gH')])
check('a tape moves a holed board a fit follows: the fit follows in the same op', not bad(s) and near(t_right(), 400)
      and near(s_left(), 400), (bad(s), t_right(), s_left()))
# ... and when the rounds of ties and tapes run out with something still moving, the worker log says so
import contextlib
import io
heard = io.StringIO()
s.model.refresh_tape_links = lambda: ['T']      # a tape that never settles
with contextlib.redirect_stdout(heard):
    s.sync(holed + [grow_x('D', 80, 625, 9, 30, 'gR')])
del s.model.refresh_tape_links
check('four rounds still moving are written in the worker log', 'still moving after 4 rounds (T)' in heard.getvalue(),
      heard.getvalue()[-300:])
s.close()

# ---------- 9. challenger round 3: units through formulas, copies, groups, round boards ----------
s = Session(os.path.join(tmp, 'tape-round3.FCStd'), fresh=True)
s.sync(base)
linked = base + [tape_edit(s, 'C', 'Constraints.Length', 'r1', *gap)]
s.sync(linked)
link_name = links(s)[0].Name
for text, word in ((f'{link_name}.Distance < 120 mm ? {link_name}.Distance / 2 : {link_name}.Distance * {link_name}.Distance',
                    'area'),
                   ('(C_len < 1 ? 5 mm : 6 mm) * 2', 'condition'),
                   ('2 mm / 1 mm', 'plain number'), ('1 in / 1 mm', 'plain number')):
    s.sync(linked)
    s.sync(linked + [expression(s, 'C', 'Constraints.Width', 'r2', text)])
    check(f'units: refused, both answers of a condition or a length over a length ({text})',
          bad(s) and word in str(bad(s)) and near(size(s, 'C', 1), 80), (bad(s), size(s, 'C', 1)))
for text in ('50', '2 * 25', '2 in', '5 cm + 1 mm'):
    s.sync(linked)
    s.sync(linked + [expression(s, 'C', 'Constraints.Width', 'r3', text)])
    check(f'units: a length or a bare number (read as mm) is taken ({text})', not bad(s), bad(s))
s.sync(linked)
s.sync(linked + [expression(s, 'C', 'Constraints.Width', 'r4', f'{link_name}.Distance * 0.5')])
check('another cell reading a tape link is refused (it would dangle when the link breaks)',
      bad(s) and 'tape' in str(bad(s)) and near(size(s, 'C', 1), 80), bad(s))
s.sync(linked)
s.sync(linked + [typed(s, 'C', 'Constraints.Length', 'r5', '/2in')])
check('a share with a unit says a share is a plain number', bad(s) and 'plain number' in str(bad(s))
      and len(links(s)) == 1, bad(s))
# a pull on a linked copy reaches the shared sketch: it resizes and breaks the link, as on C itself
s.sync(linked)
copy = linked + [dict(id='cp', type='move', targets=['C'], vector=[0, 150, 0], copy=True, new_ids=['C2'])]
s.sync(copy + [grow_x('C2', 100, 390, 9, 25, 'gc')])
check('a pull on a linked copy resizes both and breaks the link (no piece added)', not bad(s)
      and near(size(s, 'C', 0), 125) and near(size(s, 'C2', 0), 125) and not links(s)
      and len(s.model.body('C2').Group) == len(s.model.body('C').Group), (bad(s), size(s, 'C', 0), links(s)))
# a position link on a board that is then grouped: the board follows its group, the link breaks
s.sync(base + box('D', (0, 400, 0), (50, 50), 18))
placed = base + box('D', (0, 400, 0), (50, 50), 18) + [
    tape_edit(s, 'C', 'Placement.Base.x', 'r6', dict(point=[0, 0, 0]), gap[1], along=[1, 0, 0])]
s.sync(placed)
grouped = placed + [dict(id='as', type='make_assembly', targets=['C', 'D'], new_id='G', name='Pair')]
s.sync(grouped + [dict(id='mg', type='move', targets=['G'], vector=[40, 0, 0])])
check('grouped: the position link breaks and C moves with its group', not bad(s) and not links(s)
      and near(xmin(s, 'C') - xmin(s, 'D'), 300), (bad(s), xmin(s, 'C'), xmin(s, 'D'), links(s)))
s.close()
s = Session(os.path.join(tmp, 'tape-round.FCStd'), fresh=True)
rnd = base + [dict(id='cr', type='circle', plane=dict(normal=[0, 0, 1], origin=[0, 500, 0]), radius=10),
              dict(id='cb', type='new_board', target=dict(rect='cr'), distance=50, body='D')]
s.sync(rnd)
rnd += [tape_edit(s, 'D', 'Constraints.Radius', 'rr', dict(point=[200, 0, 18], body='A'),
                  dict(point=[230, 0, 18], body='A'), along=[1, 0, 0], factor=0.5)]
s.sync(rnd)
check("round board: a hole's width ÷2 into the radius", not bad(s) and near(size(s, 'D', 0), 30) and len(links(s)) == 1,
      (bad(s), size(s, 'D', 0)))
s.sync(rnd + [typed(s, 'D', 'Constraints.Radius', 'rt', '12 mm')])
check('round board: a typed radius breaks the link', not bad(s) and near(size(s, 'D', 0), 24) and not links(s),
      (bad(s), size(s, 'D', 0), links(s)))
s.close()

# ---------- 10. challenger round 4: powers, labels, copies of a placed board, rows, a round board's formula ----------
s = Session(os.path.join(tmp, 'tape-round4.FCStd'), fresh=True)
s.sync(base)
for text, word in (('pow(10 mm; Sketch.Constraints.Length / 200 mm)', 'power'), ('(10 mm) ^ (1 + 0 * 1 mm / 1 mm)', 'power'),
                   ('180 ° / 2 °', 'plain number'), ('pi * 10', 'plain number'),
                   ('1 > 0 ? <<a: b>> : 7 mm * 1 mm', 'condition')):
    s.sync(base)
    s.sync(base + [expression(s, 'C', 'Constraints.Width', 'p1', text)])
    check(f'units: refused ({text})', bad(s) and near(size(s, 'C', 1), 80), (bad(s), size(s, 'C', 1)))
for text in ('(1 > 0 ? 50 mm : 60 mm)', '1 > 0 ? (2 > 1 ? 50 mm : 1 mm) : 60 mm', '(10 mm) ^ 1'):
    s.sync(base)
    s.sync(base + [expression(s, 'C', 'Constraints.Width', 'p2', text)])
    check(f'units: taken ({text})', not bad(s), bad(s))
s.sync(base)
placed = base + [tape_edit(s, 'C', 'Placement.Base.x', 'p3', dict(point=[0, 0, 0]), gap[1], along=[1, 0, 0])]
s.sync(placed)
copied = placed + [dict(id='p4', type='move', targets=['C'], vector=[0, 150, 0], copy=True, new_ids=['Cc'])]
s.sync(copied)
s.sync(copied + [move('B', (30, 0, 0), 'p5')])
check('a copy of a position-linked board keeps the link: C follows B', not bad(s) and near(xmin(s, 'C'), 330)
      and len(links(s)) == 1, (bad(s), xmin(s, 'C'), links(s)))
s.sync(base)
other = base + [tape_edit(s, 'B', 'Constraints.Width', 'p6', dict(point=[0, 0, 18], body='A'),
                          dict(point=[0, 100, 18], body='A'), along=[0, 1, 0])]
rowed = other + [dict(id='p7', type='move', targets=['C'], vector=[0, 150, 0], copy=True, count=2, new_ids=['C2', 'C3'])]
s.sync(rowed)
s.sync(rowed + [move('C2', (10, 0, 0), 'p8'), dict(id='p9', type='delete', targets=['C3'])])
check('row ops work with a tape link elsewhere in the model', not bad(s), bad(s))
s.close()
s = Session(os.path.join(tmp, 'tape-round4b.FCStd'), fresh=True)
rnd = [dict(id='cr', type='circle', plane=dict(normal=[0, 0, 1], origin=[0, 500, 0]), radius=10),
       dict(id='cb', type='new_board', target=dict(rect='cr'), distance=50, body='D')]
s.sync(rnd)
rnd += [expression(s, 'D', 'Constraints.Radius', 'rf', '20 mm')]
s.sync(rnd)
s.sync(rnd + [typed(s, 'D', 'Constraints.Radius', 'rv', '15 mm')])
check("round board: a typed radius replaces a formula", not bad(s) and near(size(s, 'D', 0), 30), (bad(s), size(s, 'D', 0)))
s.close()

# ---------- 11. challenger round 5: a position link through rows and make unique, a sketch's own position ----------
s = Session(os.path.join(tmp, 'tape-round5.FCStd'), fresh=True)
s.sync(base)
placed = base + [tape_edit(s, 'C', 'Placement.Base.x', 'v1', dict(point=[0, 0, 0]), gap[1], along=[1, 0, 0])]
s.sync(placed)
s.sync(placed + [dict(id='v2', type='move', targets=['C'], vector=[0, 150, 0], copy=True, count=2, new_ids=['R2', 'R3'])])
check('a row of a position-linked board can be made', not bad(s), bad(s))
copied = placed + [dict(id='v3', type='move', targets=['C'], vector=[0, 150, 0], copy=True, new_ids=['C2'])]
s.sync(copied)
s.sync(copied + [dict(id='v4', type='make_unique', targets=['C']), move('B', (30, 0, 0), 'v5')])
check('make unique keeps a position link: C follows B', not bad(s) and near(xmin(s, 'C'), 330) and len(links(s)) == 1,
      (bad(s), xmin(s, 'C'), links(s)))
s.sync(base)
name, f = native(s, 'C', 'Constraints.Length')
sketch_x = base + [dict(id='v6', type='property_edit', body='C', object=name, property='Placement.Base.x', value='',
                        mode='value', expected=dict(value=next(g['value'] for o in inspect(s.model, 'C', applied=s.applied)['objects']
                                                               if o['name'] == name for g in o['fields']
                                                               if g['path'] == 'Placement.Base.x'), expression=''),
                        tape=dict(a=gap[0], b=gap[1], along=[1, 0, 0]))]
s.sync(sketch_x)
s.sync(sketch_x + [move('C', (0, 30, 0), 'v7')])
check("a tape link on a sketch's own position stays on the sketch when its board moves", not bad(s)
      and [(l.SSTarget, l.SSPath) for l in links(s)] == [(name, 'Placement.Base.x')], (bad(s), links(s)))
for text, ok in (('10 ^ 2', True), ('50 % 7 + 40', True), ('3/4"', False)):
    s.sync(base)
    s.sync(base + [expression(s, 'C', 'Constraints.Width', 'v8', text)])
    check(f'units: {"taken" if ok else "refused"} ({text})', not bad(s) if ok else ('(3/4) in' in str(bad(s))), bad(s))
s.close()

# ---------- 12. challenger round 6: detaching from a row whose first board is position-linked ----------
s = Session(os.path.join(tmp, 'tape-round6.FCStd'), fresh=True)
s.sync(base)
placed = base + [tape_edit(s, 'C', 'Placement.Base.x', 'w1', dict(point=[0, 0, 0]), gap[1], along=[1, 0, 0])]
s.sync(placed)
rowed = placed + [dict(id='w2', type='move', targets=['C'], vector=[0, 100, 0], copy=True, count=2, new_ids=['R2', 'R3'])]
s.sync(rowed)
s.sync(rowed + [dict(id='w3', type='detach', targets=['R2'])])
check('detaching a row member leaves the row where it was (no double offset)', not bad(s)
      and all(near(xmin(s, b), 300) for b in ('C', 'R2', 'R3')), (bad(s), [xmin(s, b) for b in ('C', 'R2', 'R3')]))
s.close()

# ---------- 13. challenger round 7: row ends, a round board's own size, a lost direction board, typed ratios ----------
s = Session(os.path.join(tmp, 'tape-round7.FCStd'), fresh=True)
s.sync(base)
far = base + [tape_edit(s, 'C', 'Constraints.Length', 'x1', dict(point=[200, 0, 18], body='A'), dict(point=[340, 0, 18], body='B'),
                        along=[1, 0, 0])]
s.sync(far)
rowed = far + [dict(id='x2', type='move', targets=['B'], vector=[60, 0, 0], copy=True, count=2, new_ids=['B2', 'B3'])]
s.sync(rowed)
check("a row made from an end board reads that board's own far side, not the row's", not bad(s)
      and near(size(s, 'C', 0), 140), (bad(s), size(s, 'C', 0)))
s.sync(rowed + [move('B', (20, 0, 0), 'x3')])
check('... and follows that board when the row moves', not bad(s) and near(size(s, 'C', 0), 160), (bad(s), size(s, 'C', 0)))
polar = far + [dict(id='x4', type='rotate', targets=['B'], centre=[320, -300, 0], axis=[0, 0, 1], angle=10, copy=True, count=3,
                    new_ids=['P2', 'P3', 'P4'])]
s.sync(polar)
check('a polar row made from an end board leaves the reading alone', not bad(s) and near(size(s, 'C', 0), 140),
      (bad(s), size(s, 'C', 0)))
# a round board's height: a piece pulled off its top isn't its size
s.sync([])
r = base + [dict(id='rc', type='circle', plane=dict(normal=[0, 0, 1], origin=[100, 500, 0]), radius=10),
            dict(id='rb', type='new_board', target=dict(rect='rc'), distance=50, body='D'), move('D', (40, 0, 0), 'rm')]
s.sync(r)
r += [tape_edit(s, 'C', 'Constraints.Length', 'rt', dict(point=[140, 500, 0], body='D'), dict(point=[140, 500, 50], body='D'))]
s.sync(r)
check("a round board's height goes in", not bad(s) and near(size(s, 'C', 0), 50), (bad(s), size(s, 'C', 0)))
s.sync(r + [dict(id='rr', type='rect', plane=dict(on=dict(body='D', normal=[0, 0, 1], point=[140, 500, 50])), size=[4, 4]),
            dict(id='rp', type='push_pull', target=dict(rect='rr'), distance=10)])
check("a piece pulled off the round board's top: the reading goes to the board's new top", not bad(s) and near(size(s, 'C', 0), 60),
      (bad(s), size(s, 'C', 0), s.model.tape_box(s.model.body('D'))))
# the board a reading's direction turns with is deleted: the link breaks, never a silent slant
s.sync([])
k = base + box('K', (0, 600, 0), (40, 40), 18)
s.sync(k)
k += [tape_edit(s, 'C', 'Constraints.Width', 'k1', dict(point=[200, 10, 18], body='A'), dict(point=[300, 50, 18], body='B'),
                along=[1, 0, 0], along_body='K')]
s.sync(k)
check('a reading along a third board', not bad(s) and near(size(s, 'C', 1), 100), (bad(s), size(s, 'C', 1)))
s.sync(k + [dict(id='k2', type='delete', targets=['K'])])
check('deleting the direction board breaks the link and keeps the number', not bad(s) and not links(s)
      and near(size(s, 'C', 1), 100) and broken(s, 'C'), (bad(s), size(s, 'C', 1), len(links(s))))
s.sync(base)
lk = base + [tape_edit(s, 'C', 'Constraints.Length', 'v4', *gap)]
s.sync(lk)
s.sync(lk + [typed(s, 'C', 'Constraints.Length', 'v5', '÷2.')])
check('a share that is not one plain number says so, and keeps the link', bad(s) and 'one plain number' in bad(s)[0].get('message', '')
      and len(links(s)) == 1, (bad(s), len(links(s))))
s.close()

# ---------- 14. challenger round 8: a board's box is what the board is now (pulls, fits, a row's own piece) ----------
s = Session(os.path.join(tmp, 'tape-round8.FCStd'), fresh=True)
s.sync(base)
lk = base + [tape_edit(s, 'C', 'Constraints.Length', 'y1', *gap)]
s.sync(lk)
s.sync(lk + [dict(id='y2', type='push_pull', distance=20,
                  target=dict(face=dict(body='B', normal=[-1, 0, 0], point=[300, 50, 9])))])
check('a push_pull that grows B toward A is followed', not bad(s) and near(size(s, 'C', 0), 80), (bad(s), size(s, 'C', 0)))
s.sync(lk + [dict(id='y3', type='hole', face=dict(body='A', normal=[0, 0, 1], point=[100, 50, 18]), center=[100, 50, 18],
                  diameter=8), grow_x('A', 200, 50, 9, 20, 'y4')])
check('a holed board grown on the tape side is followed', not bad(s) and near(size(s, 'C', 0), 80), (bad(s), size(s, 'C', 0)))
s.sync(lk + [dict(id='y5', type='rotate', targets=['B'], centre=[320, -300, 0], axis=[0, 0, 1], angle=10, copy=True, count=3,
                  new_ids=['Q2', 'Q3']),
             dict(id='y6', type='resize_stock', distance=20,
                  target=dict(face=dict(body='B', normal=[-1, 0, 0], point=[300, 50, 9])))])
gap_now = xmin(s, 'B') - 200
check("a polar row's first board, grown: the reading is that board's gap", not bad(s) and near(size(s, 'C', 0), gap_now),
      (bad(s), size(s, 'C', 0), gap_now))
s.sync([])
fitted = base + box('D', (0, 400, 0), (50, 50), 18) + [dict(id='y7', type='fit', body='D', axis=0, target_body='B',
                                                             face=dict(normal=[-1, 0, 0], point=[300, 50, 9]), fit_mode=0)]
s.sync(fitted)
fitted += [tape_edit(s, 'C', 'Constraints.Length', 'y8', dict(point=[0, 400, 18], body='D'), dict(point=[300, 400, 18], body='D'),
                     along=[1, 0, 0])]
s.sync(fitted)
check('a board fitted to B gives its fitted length', not bad(s) and near(size(s, 'C', 0), 300), (bad(s), size(s, 'C', 0)))
s.sync(fitted + [move('B', (40, 0, 0), 'y9')])
check('... and follows when the fit follows B', not bad(s) and near(size(s, 'C', 0), size(s, 'D', 0)) and near(size(s, 'C', 0), 340),
      (bad(s), size(s, 'C', 0), size(s, 'D', 0)))
s.close()

# ---------- 15. challenger round 9: a piece pulled off a board with no stock keeps the frame its ends are in ----------
s = Session(os.path.join(tmp, 'tape-round9.FCStd'), fresh=True)
o = base + [dict(id='zc', type='circle', plane=dict(normal=[0, 0, 1], origin=[0, 500, 0]), radius=10),
            dict(id='zb', type='new_board', target=dict(rect='zc'), distance=50, body='D')]
s.sync(o)
o += [tape_edit(s, 'C', 'Constraints.Length', 'z1', dict(point=[-10, 500, 50], body='D'), dict(point=[10, 500, 50], body='D'),
                along=[1, 0, 0])]
s.sync(o)
s.sync(o + [dict(id='z2', type='rect', plane=dict(on=dict(body='D', normal=[0, 0, 1], point=[0, 500, 50])), size=[4, 4], x=[1, 1, 0]),
            dict(id='z3', type='push_pull', target=dict(rect='z2'), distance=10)])
check("a turned square pulled off a round board's top leaves its diameter reading", not bad(s) and near(size(s, 'C', 0), 20),
      (bad(s), size(s, 'C', 0)))
s.sync([])
fit = o[:-1] + box('T', (-50, 450, 100), (100, 100), 18) + [
    dict(id='y2r', type='rect', plane=dict(on=dict(body='D', normal=[0, 0, 1], point=[0, 500, 50])), size=[4, 4], x=[1, 1, 0]),
    dict(id='y3p', type='push_pull', target=dict(rect='y2r'), distance=10)]
s.sync(fit)
fit += [tape_edit(s, 'C', 'Constraints.Length', 'y4t', dict(point=[-10, 500, 0], body='D'), dict(point=[10, 500, 0], body='D'),
                  along=[1, 0, 0])]
s.sync(fit)
s.sync(fit + [dict(id='y5f', type='fit', body='D', axis=2, target_body='T', face=dict(normal=[0, 0, -1], point=[0, 500, 100]),
                   fit_mode=0)])
check("fitting a round board with a turned piece on it leaves its diameter reading", not bad(s) and near(size(s, 'C', 0), 20),
      (bad(s), size(s, 'C', 0)))
lf = [dict(id='z4', type='rect', plane=dict(origin=[0, 900, 0], normal=[0, 0, 1]), size=[60, 40]),
      dict(id='z5', type='rect', plane=dict(origin=[0, 900, 100], normal=[0, 0, 1]), size=[60, 40]),
      dict(id='z6', type='loft', sections=[dict(rect='z4'), dict(rect='z5')], body='E')]
s.sync(base + lf)
lofted = base + lf + [tape_edit(s, 'C', 'Constraints.Length', 'z7', dict(point=[0, 900, 0], body='E'),
                                dict(point=[0, 900, 100], body='E'), along=[0, 0, 1])]
s.sync(lofted)
s.sync(lofted + [dict(id='z8', type='rect', plane=dict(on=dict(body='E', normal=[1, 0, 0], point=[60, 920, 50])), size=[10, 10]),
                 dict(id='z9', type='push_pull', target=dict(rect='z8'), distance=15)])
check("a piece pulled off a loft's side is taken and leaves its height reading", not bad(s) and near(size(s, 'C', 0), 100),
      (bad(s), size(s, 'C', 0)))
s.close()

# ---------- 16. challenger round 11: a board rebuilt on other axes (a Solid Tools trim) breaks the link ----------
s = Session(os.path.join(tmp, 'tape-round11.FCStd'), fresh=True)
wall = base + [dict(id='w1r', type='rect', plane=dict(normal=[0, -1, 0], origin=[0, 400, 0]), corner=[0, 0], size=[120, 40]),
               dict(id='w1p', type='new_board', target=dict(rect='w1r'), distance=18, body='D')] + box('E', (50, 370, 10), (20, 40), 10)
s.sync(wall)
wall += [tape_edit(s, 'C', 'Constraints.Length', 'w2', dict(point=[0, 382, 0], body='D'), dict(point=[120, 400, 0], body='D'))]
s.sync(wall)
before = size(s, 'C', 0)
s.sync(wall + [dict(id='w3', type='solid', kind='trim', targets=['E', 'D'])])
check('a trim that rebuilds a wall-drawn board on other axes breaks the link and keeps the number', not bad(s)
      and not links(s) and near(size(s, 'C', 0), before) and broken(s, 'C'), (bad(s), len(links(s)), size(s, 'C', 0), before))
s.sync(wall + [dict(id='w4', type='rotate', targets=['D'], centre=[0, 400, 0], axis=[0, 0, 1], angle=30), move('D', (5, 0, 0), 'w5')])
check('turning and moving that board keeps the link', not bad(s) and len(links(s)) == 1 and near(size(s, 'C', 0), before),
      (bad(s), len(links(s)), size(s, 'C', 0)))
name, f = native(s, 'D', 'Placement.Spin')
s.sync(wall + [dict(id='w6', type='property_edit', body='D', object=name, property='Placement.Spin', value='30', mode='value',
                    expected=dict(value=f['value'], expression=f['expression']))])
check("spinning the board's profile in Properties keeps the link (a turn, not a rebuild)", not bad(s) and len(links(s)) == 1
      and near(size(s, 'C', 0), before), (bad(s), len(links(s)), size(s, 'C', 0)))
s.close()

# ---------- 17. H620: a pull takes its length from the tape, live ----------
s = Session(os.path.join(tmp, 'tape-pull.FCStd'), fresh=True)
s.sync(base)
pull = [dict(id='h1r', type='rect', plane=dict(normal=[0, 0, 1], origin=[0, 300, 0]), corner=[0, 0], size=[30, 30]),
        dict(id='h1', type='new_board', target=dict(rect='h1r'), distance=100, body='P',
             tape=dict(a=dict(point=[200, 0, 18], body='A'), b=dict(point=[300, 0, 18], body='B')))]
check('contract: a pull with a tape is valid', validate(pull[1]) is None, validate(pull[1]))
s.sync(base + pull)
check('pull tape: the new piece is the 100 mm gap tall, one link', not bad(s) and len(links(s)) == 1
      and near(size(s, 'P', 2), 100), (bad(s), len(links(s)), size(s, 'P', 2)))
s.sync(base + pull + [move('B', (30, 0, 0), 'h2')])
check('pull tape: moving B follows the pull to 130', not bad(s) and near(size(s, 'P', 2), 130), (bad(s), size(s, 'P', 2)))
s.sync(base + pull)
check('pull tape: undo takes it back to 100', not bad(s) and near(size(s, 'P', 2), 100), (bad(s), size(s, 'P', 2)))
s.close()

print(f"TAPE LINK TESTS: {R[0]} passed, {R[1]} failed", flush=True)
sys.exit(1 if R[1] else 0)

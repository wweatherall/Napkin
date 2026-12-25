"""T345 linked values: a pull, cut or separate piece that goes a share of the way to another board's face (typed ÷2
while pointing at the face) keeps that share as the face moves, and Properties shows it as a linked cell where ÷3
changes the share and a plain number breaks the link (William's rule, 2026-12-17).

  freecadcmd worker/test_linked_values.py        (TESTDIR=<folder> for its files)"""
import os
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_native_common import R, check
from session import Session
from object_properties import inspect, typed_share
from op_contracts import validate

tmp = os.environ.get("TESTDIR")
if tmp is None:
    scratch = Path(__file__).resolve().parents[1] / "scratch"
    scratch.mkdir(exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="napkin-linked-values-", dir=scratch)
    (Path(tmp) / ".metadata_never_index").touch()
os.makedirs(tmp, exist_ok=True)


def box(bid, origin, size, height):
    return [dict(id=bid + 'r', type='rect', plane=dict(normal=[0, 0, 1], origin=list(origin)), corner=[0, 0],
                 size=list(size)),
            dict(id=bid + 'p', type='new_board', target=dict(rect=bid + 'r'), distance=height, body=bid)]


def on_top(rid, body, point, size):
    return dict(id=rid, type='rect', plane=dict(on=dict(body=body, normal=[0, 0, 1], point=list(point))),
                size=list(size))


def pull(pid, rid, d, to_face=None):
    op = dict(id=pid, type='push_pull', target=dict(rect=rid), distance=d)
    if to_face is not None:
        op['to_face'] = to_face
    return op


def grow(bid, top, d, oid):
    return dict(id=oid, type='resize_stock', distance=d,
                target=dict(face=dict(body=bid, normal=[0, 0, 1], point=list(top))))


def move(bid, delta, oid):
    return dict(id=oid, type='move', targets=[bid], vector=list(delta))


def zmax(sess, bid):
    return sess.model.world_shape(sess.model.body(bid)).BoundBox.ZMax


def zmin_at(sess, bid, x, y):
    import Part
    import FreeCAD as App
    line = Part.makeLine(App.Vector(x, y, 500), App.Vector(x, y, -500))
    cut = sess.model.world_shape(sess.model.body(bid)).common(line)
    return max(v.Point.z for v in cut.Vertexes) if cut.Vertexes else None


def ztop_at(sess, bid, x, y):
    """Highest solid z straight down a line through (x, y)."""
    import Part
    import FreeCAD as App
    line = Part.makeLine(App.Vector(x, y, 500), App.Vector(x, y, -500))
    cut = sess.model.world_shape(sess.model.body(bid)).common(line)
    return cut.BoundBox.ZMax if cut.Vertexes else None


def bad(sess):
    return [e for e in sess.status() if e['status'] != 'ok']


def near(a, b):
    return a is not None and abs(a - b) < 0.01


def linked_fields(sess, bid):
    out = []
    for section in inspect(sess.model, bid, applied=sess.applied).get('sections', []):
        for f in section.get('fields', []):
            if f.get('link'):
                out.append(f)
    return out


def all_link_fields(props):
    found = []

    def walk(x):
        if isinstance(x, dict):
            if isinstance(x.get('link'), dict):
                found.append(x)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(props)
    return found


base = box('src', (0, 0, 0), (200, 100), 18) + box('tall', (300, 0, 0), (40, 40), 60)
shape = [on_top('pr', 'src', (50, 50, 18), (40, 40))]
half_tall = dict(normal=[0, 0, 1], point=[320, 20, 60], body='tall', factor=0.5)

# ---------- 1. ÷2 to the tall board's top: half of the 42 mm way, and it keeps half ----------
s = Session(os.path.join(tmp, 'linked-values.FCStd'), fresh=True)
linked = base + shape + [pull('pp', 'pr', 21, half_tall)]
s.sync(linked)
check('share: ÷2 pull ends halfway to the face', not bad(s) and near(zmax(s, 'src'), 39), (bad(s), zmax(s, 'src')))
ties = [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')]
check('share: reported as a live tie', [(t['kind'], t['board'], t['target_board']) for t in ties]
      == [('pad_face', 'src', 'tall')], ties)
grown = linked + [grow('tall', (320, 20, 60), 20, 'g1')]
s.sync(grown)
check('share: follows the target growing, still half', not bad(s) and near(zmax(s, 'src'), 49), (bad(s), zmax(s, 'src')))
moved = grown + [move('tall', (30, 0, 15), 'mv1')]
s.sync(moved)
check('share: follows the target moving', not bad(s) and near(zmax(s, 'src'), 56.5), (bad(s), zmax(s, 'src')))
how, _ = s.sync(linked)
check('share: undo brings back the first half', how.startswith('undid') and near(zmax(s, 'src'), 39),
      (how, zmax(s, 'src')))
s.sync(moved)
check('share: redo follows again', near(zmax(s, 'src'), 56.5), zmax(s, 'src'))
expected = (round(zmax(s, 'src'), 4), round(s.model.world_shape(s.model.body('src')).Volume, 3))
f = Session(os.path.join(tmp, 'linked-values-fresh.FCStd'), fresh=True)
f.sync(moved)
got = (round(zmax(f, 'src'), 4), round(f.model.world_shape(f.model.body('src')).Volume, 3))
check('share: incremental result equals a fresh build', got == expected, (got, expected))
f.close()
s.save()
path = s.path
s.close()
s = Session(path)
check('share: reopen keeps the end', near(zmax(s, 'src'), 56.5), zmax(s, 'src'))
s.sync(moved + [move('tall', (0, 0, -15), 'mv2')])
check('share: still half after reopening', not bad(s) and near(zmax(s, 'src'), 49), (bad(s), zmax(s, 'src')))

# ---------- 2. Properties: a linked cell; ÷3 changes the share, a number breaks the link ----------
s.sync(linked)
fields = all_link_fields(inspect(s.model, 'src', applied=s.applied))
lf = fields[0] if fields else {}
check('cell: Properties shows one linked length', len(fields) == 1, fields)
link = lf.get('link', {})
check('cell: names the board, its face and the share',
      link.get('board') == 'tall' and link.get('face') == 'top face' and link.get('divisor') == 2
      and link.get('can_share') is True and '÷ 2' in lf.get('source', ''), lf)
check('cell: distance is the whole way to the face', near(link.get('distance_mm'), 42), link)
edit = lf.get('edit', {})
third = linked + [dict(id='e3', type='property_edit', body='src', object=edit.get('object'), property='Length',
                       value='÷3', mode='value', expected=edit.get('expected'))]
s.sync(third)
check('cell: ÷3 goes a third of the way', not bad(s) and near(zmax(s, 'src'), 32), (bad(s), zmax(s, 'src')))
s.sync(third + [grow('tall', (320, 20, 60), 18, 'g3')])
check('cell: a third follows the face', not bad(s) and near(zmax(s, 'src'), 38), (bad(s), zmax(s, 'src')))
lf3 = (all_link_fields(inspect(s.model, 'src', applied=s.applied)) or [{}])[0]
check('cell: shows ÷ 3 after the edit', lf3.get('link', {}).get('divisor') == 3, lf3)
plain = third + [dict(id='e4', type='property_edit', body='src', object=edit.get('object'), property='Length',
                      value='25 mm', mode='value')]
s.sync(third)
s.sync(plain)
check('cell: a plain number unlinks at that length', not bad(s) and near(zmax(s, 'src'), 43), (bad(s), zmax(s, 'src')))
boards, _ = s.export(os.path.join(tmp, 'lv-out'), write_boards=True)
broken = next(b for b in boards if b['id'] == 'src').get('broken_ties', [])
check('cell: unlinking reports the broken link (the window crumbles it)', [t['kind'] for t in broken] == ['pad_face'],
      broken)
s.sync(plain + [grow('tall', (320, 20, 60), 18, 'g3')])
check('cell: an unlinked length stays put', not bad(s) and near(zmax(s, 'src'), 43), (bad(s), zmax(s, 'src')))
check('cell: no linked cell once unlinked', not all_link_fields(inspect(s.model, 'src', applied=s.applied)))
past = linked + [dict(id='e5', type='property_edit', body='src', object=edit.get('object'), property='Length',
                     value='÷0.5', mode='value')]
s.sync(past)
check('cell: ÷0.5 goes twice the way, past the face (William, PR #10)', not bad(s) and near(zmax(s, 'src'), 102)
      and [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')], (bad(s), zmax(s, 'src')))
s.sync(past + [grow('tall', (320, 20, 60), 10, 'g5')])
check('cell: past the face still follows it', not bad(s) and near(zmax(s, 'src'), 122), (bad(s), zmax(s, 'src')))
for name, value in (('÷0', '÷0'),):
    s.sync(linked + [dict(id='e5', type='property_edit', body='src', object=edit.get('object'), property='Length',
                          value=value, mode='value')])
    last = s.status()[-1]
    check(f'cell: refused, {name}', last['status'] == 'failed' and near(zmax(s, 'src'), 39), last)
s.sync(linked + [dict(id='e6', type='property_edit', body='src', object=edit.get('object'), property='Length',
                      value='÷100000', mode='value')])
last = s.status()[-1]
check('cell: a share too small to make is refused', last['status'] == 'failed' and near(zmax(s, 'src'), 39), last)
s.sync(linked)
s.sync(linked + [dict(id='e7', type='property_edit', body='src', object=edit.get('object'), property='Length',
                      value='10 mm + 5 mm', mode='expression')])
check('cell: an expression of its own unlinks too', not bad(s) and near(zmax(s, 'src'), 33)
      and not [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')], (bad(s), zmax(s, 'src'), [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')]))
s.sync(linked + [dict(id='e7', type='property_edit', body='src', object=edit.get('object'), property='Length',
                      value='10 mm + 5 mm', mode='expression'), grow('tall', (320, 20, 60), 18, 'g3')])
check('cell: and stays at its own length when the face moves', not bad(s) and near(zmax(s, 'src'), 33),
      (bad(s), zmax(s, 'src')))
check('typed share: parses ÷2, /4, ÷1.5, ÷0.5 and ÷-2',
      (typed_share('÷2'), typed_share(' / 4 '), typed_share('÷1.5'), typed_share('÷0.5'), typed_share('÷-2'))
      == (2.0, 4.0, 1.5, 0.5, -2.0))
check('typed share: a number is not a share', typed_share('25') is None and typed_share('2/3') is None)

# ---------- 2c. the other sign in the cell: the end goes the other way, still linked (William, 2026-12-18) ----------
def cell_edit(eid, sess, bid, value):
    lf = (all_link_fields(inspect(sess.model, bid, applied=sess.applied)) or [{}])[0]
    e = lf.get('edit', {})
    return dict(id=eid, type='property_edit', body=bid, object=e.get('object'), property='Length', value=value,
                mode='value', expected=e.get('expected'))


s.sync(linked)
flip = linked + [cell_edit('f1', s, 'src', '÷-4')]
s.sync(flip)
check('flip: ÷2 to ÷-4 turns the pull into a cut a quarter of the way down, linked',
      not bad(s) and near(ztop_at(s, 'src', 70, 70), 7.5) and near(zmax(s, 'src'), 18)
      and [t['kind'] for t in [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')]] == ['pocket_face'], (bad(s), ztop_at(s, 'src', 70, 70),
                                                                          [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')]))
boards, _ = s.export(os.path.join(tmp, 'lv-flip'), write_boards=True)
check('flip: the link is not reported broken (no crumble)',
      not next(b for b in boards if b['id'] == 'src').get('broken_ties'), boards)
fc = (all_link_fields(inspect(s.model, 'src', applied=s.applied)) or [{}])[0]
check('flip: the cell shows ÷ -4 and the whole way to the face', fc.get('link', {}).get('divisor') == -4
      and near(fc.get('link', {}).get('distance_mm'), 42) and '÷ -4' in fc.get('source', ''), fc)
flip_grown = flip + [grow('tall', (320, 20, 60), 20, 'fg')]
s.sync(flip_grown)
check('flip: follows the face (20 farther, the cut 5 deeper)', not bad(s) and near(ztop_at(s, 'src', 70, 70), 2.5),
      (bad(s), ztop_at(s, 'src', 70, 70)))
back = flip_grown + [cell_edit('f2', s, 'src', '÷2')]
s.sync(back)
check('flip: ÷2 again in the same cell is a pull halfway up, linked', not bad(s) and near(zmax(s, 'src'), 49)
      and [t['kind'] for t in [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')]] == ['pad_face'], (bad(s), zmax(s, 'src'), [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')]))
back_moved = back + [move('tall', (0, 0, 10), 'fm')]
s.sync(back_moved)
check('flip: and follows the face again', not bad(s) and near(zmax(s, 'src'), 54), (bad(s), zmax(s, 'src')))
expected = (round(ztop_at(s, 'src', 70, 70), 4), round(s.model.world_shape(s.model.body('src')).Volume, 3))
f = Session(os.path.join(tmp, 'linked-values-flip-fresh.FCStd'), fresh=True)
f.sync(back_moved)
got = (round(ztop_at(f, 'src', 70, 70), 4), round(f.model.world_shape(f.model.body('src')).Volume, 3))
check('flip: incremental result equals a fresh build', not bad(f) and got == expected, (bad(f), got, expected))
f.close()
how, _ = s.sync(flip)
check('flip: undo brings back the linked cut', how.startswith('undid') and near(ztop_at(s, 'src', 70, 70), 7.5)
      and [t['kind'] for t in [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')]] == ['pocket_face'], (how, ztop_at(s, 'src', 70, 70)))
how, _ = s.sync(linked)
check('flip: undo again brings back the linked pull', near(zmax(s, 'src'), 39)
      and [t['kind'] for t in [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')]] == ['pad_face'], (how, zmax(s, 'src')))
s.sync(back_moved)
check('flip: redo of both', not bad(s) and near(zmax(s, 'src'), 54), (bad(s), zmax(s, 'src')))
s.sync(flip)
s.save()
s.close()
s = Session(path)
check('flip: reopen keeps the cut', near(ztop_at(s, 'src', 70, 70), 7.5), ztop_at(s, 'src', 70, 70))
s.sync(flip + [grow('tall', (320, 20, 60), 20, 'fg')])
check('flip: still linked after reopening', not bad(s) and near(ztop_at(s, 'src', 70, 70), 2.5),
      (bad(s), ztop_at(s, 'src', 70, 70)))
s.sync(linked)

# ---------- 2d. a flipped end acts like one made that way (challenger, round 1) ----------
side_cut = base + [dict(id='tc', type='rect', plane=dict(on=dict(body='tall', normal=[-1, 0, 0], point=[300, 20, 20])),
                        size=[10, 10]), pull('tcp', 'tc', -5)]   # a cut in the tall board's side: no native expression
for kind, pre in (('plain', base), ('cut-sided', side_cut)):
    s.sync(pre + shape + [pull('pp', 'pr', 21, half_tall)])
    flipped = pre + shape + [pull('pp', 'pr', 21, half_tall), cell_edit('f5', s, 'src', '÷-4')]
    beside = [on_top('pr2', 'src', (130, 50, 18), (20, 20)), pull('pq', 'pr2', -10.5)]
    s.sync(flipped + beside + [grow('tall', (320, 20, 60), 20, 'g9')])
    check(f'flip ({kind} target): a plain cut beside of the same depth stays its own, unlinked',
          not bad(s) and near(ztop_at(s, 'src', 140, 60), 7.5) and near(ztop_at(s, 'src', 70, 70), 2.5),
          (bad(s), ztop_at(s, 'src', 140, 60), ztop_at(s, 'src', 70, 70)))
    floor = [dict(id='pf', type='push_pull', distance=2,
                  target=dict(face=dict(body='src', normal=[0, 0, 1], point=[70, 70, 7.5])))]
    s.sync(flipped + floor + [grow('tall', (320, 20, 60), 20, 'g9')])
    check(f'flip ({kind} target): pushing the flipped cut\'s floor unlinks it, as on a cut made that way (I26b)',
          not bad(s) and near(ztop_at(s, 'src', 70, 70), 9.5) and not [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')],
          (bad(s), ztop_at(s, 'src', 70, 70), [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')]))
low = box('low', (300, 200, 0), (40, 40), 10)
floored = base + low + [on_top('cr', 'src', (150, 50, 18), (30, 30)),
                        pull('cp', 'cr', -4, dict(normal=[0, 0, 1], point=[320, 220, 10], body='low', factor=0.5)),
                        on_top('br', 'src', (60, 50, 18), (20, 20)),
                        pull('bp', 'br', -4, dict(normal=[0, 0, 1], point=[160, 60, 14], body='src'))]
s.sync(floored)
lf_cut = next(f for f in all_link_fields(inspect(s.model, 'src', applied=s.applied)) if f['link']['board'] == 'low')
s.sync(floored + [dict(id='f6', type='property_edit', body='src', object=lf_cut['edit']['object'], property='Length',
                       value='÷-2', mode='value', expected=lf_cut['edit']['expected'])])
boards, _ = s.export(os.path.join(tmp, 'lv-floor'), write_boards=True)
broken = next(b for b in boards if b['id'] == 'src').get('broken_ties', [])
check('flip: a cut down to the flipped cut\'s floor keeps its depth, unlinked, and says so (crumble)',
      not bad(s) and near(ztop_at(s, 'src', 65, 55), 14) and [t['kind'] for t in broken] == ['pocket_floor'],
      (bad(s), ztop_at(s, 'src', 65, 55), broken))
s.sync(floored + [dict(id='f6', type='property_edit', body='src', object=lf_cut['edit']['object'], property='Length',
                       value='÷-2', mode='value', expected=lf_cut['edit']['expected']), move('low', (0, 0, 4), 'mvf')])
check('flip: and stays put when the low board moves', not bad(s) and near(ztop_at(s, 'src', 65, 55), 14),
      (bad(s), ztop_at(s, 'src', 65, 55)))
# a formula typed in another cell that names the flipped end follows the new feature (challenger, round 2)
def feature_of(sess, bid, oid):
    import plane_fit
    return next(o for o in plane_fit._def(sess.model.body(bid))[0].Group if getattr(o, 'SSOp', '') == oid)


later = linked + [on_top('xr', 'src', (150, 50, 18), (20, 20)), pull('xp', 'xr', 7)]
s.sync(later)
named = later + [dict(id='e8', type='property_edit', body='src', object=feature_of(s, 'src', 'xp').Name,
                      property='Length', value=f"{feature_of(s, 'src', 'pp').Name}.Length / 3", mode='expression')]
s.sync(named)
named_flip = named + [cell_edit('f7', s, 'src', '÷-4')]
s.sync(named_flip)
s.sync(named_flip + [grow('tall', (320, 20, 60), 20, 'g10')])
check('flip: a formula in a later pull that names the end follows the new feature',
      not bad(s) and near(feature_of(s, 'src', 'xp').Length.Value, 15.5 / 3)
      and feature_of(s, 'src', 'pp').Name in str(feature_of(s, 'src', 'xp').ExpressionEngine),
      (bad(s), s.status()[-2:], feature_of(s, 'src', 'xp').ExpressionEngine))
import plane_fit
s.sync(floored)
cut_a = next(o.Name for o in plane_fit._def(s.model.body('src'))[0].Group if getattr(o, 'SSOp', '') == 'cp')
typed = floored + [dict(id='e9', type='property_edit', body='src', property='Length', mode='expression',
                        object=next(o.Name for o in plane_fit._def(s.model.body('src'))[0].Group
                                    if getattr(o, 'SSOp', '') == 'bp'), value=f'{cut_a}.Length + 1 mm')]
s.sync(typed)
lf_cut = next(f for f in all_link_fields(inspect(s.model, 'src', applied=s.applied)) if f['link']['board'] == 'low')
s.sync(typed + [dict(id='f8', type='property_edit', body='src', object=lf_cut['edit']['object'], property='Length',
                     value='÷-2', mode='value', expected=lf_cut['edit']['expected'])])
b_cut = next(o for o in plane_fit._def(s.model.body('src'))[0].Group if getattr(o, 'SSOp', '') == 'bp')
check('flip: a formula typed in the floor cut\'s cell is kept, naming the new feature (challenger, round 3)',
      not bad(s) and any(cut_a not in e and '.Length + 1 mm' in e for _, e in b_cut.ExpressionEngine),
      (bad(s), b_cut.ExpressionEngine))
s.sync(linked)

# ---------- 2a. units: a linked length stays a length (William, PR #10) ----------
for name, value, mode in (('÷ a length (/2 mm)', '÷2 mm', 'value'), ('/ a length (/ 2mm)', '/ 2mm', 'value'),
                          ('÷ an area', '÷2 mm^2', 'value'), ('÷ a length in an expression', '÷ (2 mm)', 'value'),
                          ('a length times a length', '10 mm * 10 mm', 'value'),
                          ('an area as an expression', '10 mm * 10 mm', 'expression'),
                          ('a length over a length as an expression', '30 mm / 2 mm', 'expression')):
    s.sync(linked + [dict(id='u1', type='property_edit', body='src', object=edit.get('object'), property='Length',
                          value=value, mode=mode)])
    last = s.status()[-1]
    check(f'units: refused, {name}', last['status'] == 'failed' and near(zmax(s, 'src'), 39)
          and [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')], (last, zmax(s, 'src')))
s.sync(linked + [dict(id='u2', type='property_edit', body='src', object=edit.get('object'), property='Length',
                      value='10 * 2', mode='expression')])
check('units: plain arithmetic is millimetres, like a typed 25 (it unlinks)', not bad(s) and near(zmax(s, 'src'), 38),
      (bad(s), zmax(s, 'src')))
s.sync(linked + [dict(id='u3', type='property_edit', body='src', object=edit.get('object'), property='Length',
                      value='40 mm / 2', mode='expression')])
check('units: a length over a plain number is a length (it unlinks)', not bad(s) and near(zmax(s, 'src'), 38),
      (bad(s), zmax(s, 'src')))
s.sync(linked)

# ---------- 2b. a share beside a plain pull of the same length stays its own linked pull (challenger, round 2) ----------
beside = base + shape + [on_top('pr2', 'src', (120, 50, 18), (20, 20)), pull('pq', 'pr2', 21)]
s.sync(beside + [pull('pp', 'pr', 21, half_tall), grow('tall', (320, 20, 60), 20, 'g1')])
check('beside: a share next to a plain pull of the same length keeps its link, and the plain one stays',
      not bad(s) and near(ztop_at(s, 'src', 70, 70), 49) and near(ztop_at(s, 'src', 130, 60), 39),
      (bad(s), ztop_at(s, 'src', 70, 70), ztop_at(s, 'src', 130, 60)))

# ---------- 3. a cut ÷2 to a lower board's top ----------
low = box('low', (300, 200, 0), (40, 40), 10)
cut = base + low + [on_top('cr', 'src', (150, 50, 18), (30, 30)),
                    pull('cp', 'cr', -4, dict(normal=[0, 0, 1], point=[320, 220, 10], body='low', factor=0.5))]
s.sync(cut)
check('cut: ÷2 floor halfway down to the low board', not bad(s) and near(zmin_at(s, 'src', 160, 60), 14),
      (bad(s), zmin_at(s, 'src', 160, 60)))
s.sync(cut + [move('low', (0, 0, 4), 'mvl')])
check('cut: floor keeps half as the low board rises', not bad(s) and near(zmin_at(s, 'src', 160, 60), 16),
      (bad(s), zmin_at(s, 'src', 160, 60)))

# ---------- 4. a separate piece ÷2 ----------
sep = base + shape + [dict(id='sp', type='new_board', target=dict(rect='pr'), distance=21, body='sep',
                           to_face=dict(half_tall))]
s.sync(sep)
check('separate: ÷2 new piece ends halfway', not bad(s) and near(zmax(s, 'sep'), 39) and near(zmax(s, 'src'), 18),
      (bad(s), zmax(s, 'sep'), zmax(s, 'src')))
s.sync(sep + [grow('tall', (320, 20, 60), 20, 'g1')])
check('separate: follows the face', not bad(s) and near(zmax(s, 'sep'), 49), (bad(s), zmax(s, 'sep')))
s.sync(sep)
s.sync(sep + [dict(id='del', type='delete', targets=['tall'])])
boards, _ = s.export(os.path.join(tmp, 'lv-out2'), write_boards=True)
broken = next(b for b in boards if b['id'] == 'sep').get('broken_ties', [])
check('separate: deleting the target breaks the link and keeps the length',
      not bad(s) and near(zmax(s, 'sep'), 39) and [t['kind'] for t in broken] == ['pad_face'], (bad(s), broken))

# ---------- 5. what's refused ----------
# ---------- 4b. past the face and the other way, as the arithmetic says (William, PR #10) ----------
twice = base + shape + [pull('pp', 'pr', 84, dict(half_tall, factor=2.0))]
s.sync(twice)
check('past: ÷0.5 pull ends twice the way, past the face', not bad(s) and near(zmax(s, 'src'), 102)
      and [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')], (bad(s), zmax(s, 'src')))
s.sync(twice + [grow('tall', (320, 20, 60), 10, 'g6')])
check('past: follows the face', not bad(s) and near(zmax(s, 'src'), 122), (bad(s), zmax(s, 'src')))
away = base + shape + [pull('pp', 'pr', -10.5, dict(half_tall, factor=-0.25))]
s.sync(away)
check('other way: ÷-4 toward the face is a cut a quarter of the way down, linked',
      not bad(s) and near(ztop_at(s, 'src', 70, 70), 7.5) and near(zmax(s, 'src'), 18) and [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')],
      (bad(s), ztop_at(s, 'src', 70, 70), [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')]))
s.sync(away + [grow('tall', (320, 20, 60), -10, 'g7')])
check('other way: follows the face (the face comes 10 nearer, the cut 2.5 shallower)',
      not bad(s) and near(ztop_at(s, 'src', 70, 70), 10), (bad(s), ztop_at(s, 'src', 70, 70)))
cell = (all_link_fields(inspect(s.model, 'src', applied=s.applied)) or [{}])[0].get('link', {})
check('other way: the cell shows ÷ -4 and the whole way to the face', cell.get('divisor') == -4
      and near(cell.get('distance_mm'), 32), cell)

s.sync(away)
s.sync(away + [cell_edit('f3', s, 'src', '÷4')])
check('flip: a ÷-4 cut typed ÷4 becomes a pull a quarter of the way up, linked',
      not bad(s) and near(zmax(s, 'src'), 28.5) and near(ztop_at(s, 'src', 70, 70), 28.5)
      and [t['kind'] for t in [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')]] == ['pad_face'], (bad(s), zmax(s, 'src'), [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')]))
s.sync(sep)
s.sync(sep + [cell_edit('f4', s, 'sep', '÷-2')])
check('flip: a separate piece ÷-2 grows half the way down from its drawing, linked',
      not bad(s) and near(zmax(s, 'sep'), 18) and near(s.model.world_shape(s.model.body('sep')).BoundBox.ZMin, -3)
      and [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')], (bad(s), zmax(s, 'sep'), s.model.world_shape(s.model.body('sep')).BoundBox))
s.sync(sep + [cell_edit('f4', s, 'sep', '÷-2'), grow('tall', (320, 20, 60), 20, 'g8')])
check('flip: the piece follows the face', not bad(s)
      and near(s.model.world_shape(s.model.body('sep')).BoundBox.ZMin, -13), (bad(s), s.model.world_shape(s.model.body('sep')).BoundBox))

for name, face in (('zero', dict(half_tall, factor=0)),
                   ('no board', dict(normal=[0, 0, 1], point=[320, 20, 60], factor=0.5))):
    s.sync(base + shape + [pull('pp', 'pr', 21, face)])
    last = s.status()[-1]
    check(f'refused: a share {name}', last['status'] == 'failed' and near(zmax(s, 'src'), 18), last)
other = box('other', (500, 0, 0), (40, 40), 60)
for name, ops in (('an unknown board', base + shape + [pull('pp', 'pr', 21, dict(half_tall, body='nope'))]),
                  ('a face not square to the pull', base + shape + [pull('pp', 'pr', 21, dict(half_tall, normal=[1, 0, 0],
                                                                                              point=[340, 20, 30]))]),
                  ('a distance that is not that share of the way', base + shape + [pull('pp', 'pr', 25, half_tall)]),
                  ('a share of its own board', base + shape + [pull('pp', 'pr', -9, dict(normal=[0, 0, 1], point=[60, 60, 0],
                                                                                          body='src', factor=0.5))]),
                  ('a separate piece that misses the face', base + shape + [dict(id='sp', type='new_board',
                   target=dict(rect='pr'), distance=25, body='sep', to_face=dict(half_tall))])):
    s.sync(ops)
    last = s.status()[-1]
    check(f'refused, never a silent plain number: {name}', last['status'] == 'failed' and near(zmax(s, 'src'), 18),
          last)
s.sync(base + shape + [dict(id='sp', type='new_board', target=dict(rect='pr'), distance=21, body='sep',
                            to_face=dict(half_tall), fit=dict(target=dict(body='tall', normal=[0, 0, 1],
                                                                          point=[320, 20, 60])))])
last = s.status()[-1]
check('refused: to_face with a fit on a new board', last['status'] == 'failed', last)
check('contract: push_pull to_face takes a factor',
      not validate(pull('pp', 'pr', 21, half_tall)), validate(pull('pp', 'pr', 21, half_tall)))
sep_op = sep[-1]
check('contract: new_board takes to_face', not validate(sep_op), validate(sep_op))
s.close()

print(f"LINKED VALUES TESTS: {R[0]} passed, {R[1]} failed", flush=True)
sys.exit(1 if R[1] else 0)

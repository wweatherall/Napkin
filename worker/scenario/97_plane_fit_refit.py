"""T54: refit only changed inputs, including expression-driven stock and fitted targets.
H600 (T334): a pull or cut ended on another board's face stays on that face (linked_pull)."""
import os
import statistics
import time

import plane_fit
from session import Session
from scenario.context import snap

requires = ()


def run(ctx):
    s = Session(os.path.join(ctx.TESTDIR, 'plane-refit.FCStd'), fresh=True)
    fresh = None
    original = plane_fit.update
    calls = []

    class CountRecomputes:
        def __init__(self, doc):
            self.doc = doc
            self.count = 0

        def recompute(self):
            self.count += 1
            return self.doc.recompute()

        def __getattr__(self, name):
            return getattr(self.doc, name)

    def tracked(model, board, tip, reference):
        if not ctx.unchecked:  # not the invariant checker's own rebuilds
            calls.append(board.BodyId)
        return original(model, board, tip, reference)

    def board(bid, z):
        return [dict(id=bid+'r', type='rect', plane=dict(normal=[0,0,1], origin=[0,0,z]), size=[40,20]),
                dict(id=bid+'p', type='new_board', target=dict(rect=bid+'r'), distance=20, body=bid)]

    def fit(bid, target, z=300):
        return dict(id=bid+'fit', type='fit', body=bid,
                    target_body=target, axis=2, face=dict(normal=[0, 0, -1], point=[0, 0, z]), fit_mode=0)

    def move(bid, delta):
        return dict(id='move'+bid, type='move', targets=[bid], vector=delta)

    def signature(sess):
        return snap(sess), {o.Name: (o.SSTargetId, o.SSFitResult, [tuple(p) for p in o.SSFitCorners])
                            for o in sess.doc.Objects if hasattr(o, 'SSFitResult')}

    def sync(ops):
        calls.clear()
        s.sync(ops)
        ctx.check('plane refit: operations accepted', all(e['status']=='ok' for e in s.status()), s.status()[-1])

    legs = ['leg'+str(i) for i in range(10)]  # fitted to the target: they follow it
    try:
        ops = board('target', 300) + board('other', 600)
        for i in range(10):
            bid = 'leg'+str(i)
            ops += board(bid, 0) + [fit(bid, 'target')]
        s.sync(ops)
        ctx.check('plane refit: ten fits built', all(e['status']=='ok' for e in s.status()))
        plane_fit.update = tracked
        before = signature(s)
        counter = CountRecomputes(s.doc)
        s.model.doc = counter
        sync(ops + [move('other', [10,0,0])])
        s.model.doc = s.doc
        ctx.check('plane refit: unrelated move needs only native recompute', counter.count==1, counter.count)
        ctx.check('plane refit: unrelated move updates no fits', calls == [], calls)
        ctx.check('plane refit: unrelated move reports only its board', s.status()[-1]['changed']==['other'], s.status()[-1])
        s.sync(ops)
        ctx.check('plane refit: undo restores shapes and fit text', signature(s)==before)
        samples = []
        for _ in range(15):
            start = time.perf_counter()
            s.sync(ops + [move('other', [10,0,0])])
            samples.append((time.perf_counter()-start)*1000)
            s.sync(ops)
        print('PLANE REFIT TIMING: unrelated move, 10 fits, median %.3f ms (15 samples)' % statistics.median(samples), flush=True)
        counter.count = 0
        s.model.doc = counter
        with ctx.affects(*legs): sync(ops + [move('target', [0,0,10])])
        s.model.doc = s.doc
        ctx.check('plane refit: ten fits share one additional recompute', counter.count==2, counter.count)
        ctx.check('plane refit: moving target updates all its fits once', sorted(calls)==['leg'+str(i) for i in range(10)], calls)
        ctx.check('plane refit: no duplicate changed boards', len(s.status()[-1]['changed'])==11, s.status()[-1])
        ctx.check('plane refit: target movement changes fitted geometry',
                  abs(s.model.world_shape(s.model.body('leg0')).Volume-40*20*310)<0.01)
        with ctx.affects(*legs): s.sync(ops)
        sync(ops + [move('leg0', [0,0,10])])
        ctx.check('plane refit: source movement updates only that fit', calls==['leg0'], calls)
        s.sync(ops)
        name = s.model.body('target').Name
        rename = dict(id='rename', type='property_edit', body='target', object=name, property='Label', value='Top rail', mode='value')
        sync(ops + [rename])
        ctx.check('plane refit: renamed target updates fit text', len(calls)==10 and 'Top rail' in s.model.body('leg0').Tip.SSFitResult, calls)
        other_obj = s.model.rect_obj('otherr')
        other_name = other_obj.Name
        len_prop = 'Constraints.Length' if other_obj.TypeId == 'Sketcher::SketchObject' else 'Length'
        # A third board drives a fit target dimension through a native expression.
        expression = dict(id='expression', type='property_edit', body='target', object=name,
                          property='Placement.Base.z', value=other_name + '.' + len_prop + ' + 300 mm', mode='expression')
        expr_ops = ops + [expression]
        with ctx.affects(*legs): sync(expr_ops)
        edit = dict(id='dimension', type='property_edit', body='other', object=other_name,
                    property=len_prop, value='80 mm', mode='value')
        with ctx.affects('target', *legs): sync(expr_ops + [edit])
        ctx.check('plane refit: indirect expression change updates target fits', len(calls)==10 and
                  abs(s.model.world_shape(s.model.body('leg0')).Volume-40*20*380)<0.01, calls)   # the board's z is where it is (A47): 80 + 300
        with ctx.affects(*legs): s.sync(ops)
        # T60: when a previously plain target becomes fitted, its dependents stay tied and match a fresh build.
        chain_ops = ops + [fit('target', 'other', z=600)]
        sync(chain_ops)
        ctx.check('plane refit: fitted target keeps dependents tied',
                  s.model.body('target').Tip.SSTargetId == 'other' and
                  all(s.model.body('leg'+str(i)).Tip.SSTargetId == 'target' and
                      abs(s.model.world_shape(s.model.body('leg'+str(i))).Volume - 40*20*300) < 0.01 for i in range(10)))
        fresh = Session(os.path.join(ctx.TESTDIR, 'plane-refit-chain.FCStd'), fresh=True)
        fresh.sync(chain_ops)
        ctx.check('plane refit: fitted target agrees with fresh build', signature(fresh)==signature(s))
        fresh.close()
        fresh = None
        s.sync(ops)
        final_ops = ops + [move('target', [0,0,10])]
        with ctx.affects(*legs): sync(final_ops)
        expected = signature(s)
        fresh = Session(os.path.join(ctx.TESTDIR, 'plane-refit-fresh.FCStd'), fresh=True)
        fresh.sync(final_ops)
        ctx.check('plane refit: incremental geometry and text equal fresh build', signature(fresh)==expected)
        s.save()
        path = s.path
        s.close()
        s = Session(path)
        ctx.check('plane refit: reopen retains geometry and text', signature(s)==expected)
        sync(final_ops + [move('other', [10,0,0])])
        ctx.check('plane refit: reopened unrelated operation updates no fits', calls==[], calls)
        s.sync(final_ops)
        ctx.check('plane refit: reopened undo retains geometry and text', signature(s)==expected)
        with ctx.affects(*legs): s.sync(ops)
        sync(ops + [dict(id='delete-target', type='delete', targets=['target'])])
        ctx.check('plane refit: deleted target detaches dependent fits', len(calls)==10 and
                  all(s.model.body('leg'+str(i)).Tip.SSTargetId=='' for i in range(10)), calls)

        # H565: chained Pad + PlaneFit (FeaturePython) over an earlier PlaneFit extends when its target moves.
        chained = Session(os.path.join(ctx.TESTDIR, 'plane-refit-chained-pad.FCStd'), fresh=True)
        try:
            c_ops = (
                board('low', -50)
                + board('high', 200)
                + [dict(id='midr', type='rect', plane=dict(normal=[0, 0, 1], origin=[0, 0, 0]), size=[40, 20]),
                   dict(id='midp', type='new_board', target=dict(rect='midr'), distance=100, body='mid'),
                   dict(id='midfit1', type='fit', body='mid', target_body='low', axis=2,
                        face=dict(normal=[0, 0, -1], point=[0, 0, -50]), fit_mode=0, reverse=True),
                   dict(id='midpp', type='push_pull', distance=50,
                        target=dict(face=dict(body='mid', normal=[0, 0, 1], point=[20, 10, 100])),
                        reach=['mid']),
                   dict(id='midfit2', type='fit', body='mid', target_body='high', axis=2,
                        face=dict(normal=[0, 0, 1], point=[0, 0, 220]), fit_mode=0, reverse=False)]
            )
            chained.sync(c_ops)
            ctx.check('plane refit: chained Pad + PlaneFit accepted',
                      all(e['status'] == 'ok' for e in chained.status()), chained.status())
            mid_bb = chained.model.world_shape(chained.model.body('mid')).BoundBox
            ctx.check('plane refit: chained Pad + PlaneFit initial bounds',
                      abs(mid_bb.ZMin - (-50)) < 0.01 and abs(mid_bb.ZMax - 220) < 0.01,
                      (mid_bb.ZMin, mid_bb.ZMax))
            with ctx.affects('mid'):
                chained.sync(c_ops + [move('high', [0, 0, 300])])
            mid_bb = chained.model.world_shape(chained.model.body('mid')).BoundBox
            ctx.check('plane refit: chained Pad + PlaneFit extends when target moves past Pad length',
                      abs(mid_bb.ZMin - (-50)) < 0.01 and abs(mid_bb.ZMax - 520) < 0.01
                      and abs(chained.model.world_shape(chained.model.body('mid')).Volume - 40 * 20 * 570) < 0.01,
                      (mid_bb.ZMin, mid_bb.ZMax))
            with ctx.affects('mid'):
                chained.sync(c_ops + [move('high', [0, 0, 300]), move('low', [0, 0, -40])])
            mid_bb = chained.model.world_shape(chained.model.body('mid')).BoundBox
            ctx.check('plane refit: chained PlaneFit also reflects earlier fit target move',
                      abs(mid_bb.ZMin - (-90)) < 0.01 and abs(mid_bb.ZMax - 520) < 0.01
                      and abs(chained.model.world_shape(chained.model.body('mid')).Volume - 40 * 20 * 610) < 0.01,
                      (mid_bb.ZMin, mid_bb.ZMax))
            fresh = Session(os.path.join(ctx.TESTDIR, 'plane-refit-chained-fresh.FCStd'), fresh=True)
            fresh.sync(c_ops + [move('high', [0, 0, 300]), move('low', [0, 0, -40])])
            ctx.check('plane refit: chained Pad + PlaneFit matches fresh build',
                      signature(fresh) == signature(chained))
        finally:
            chained.close()
    finally:
        plane_fit.update = original
        s.close()
        if fresh:
            fresh.close()
    linked_pull(ctx)


def linked_pull(ctx):
    """H600 / T334: a shape pulled (or cut) to another board's face follows that face; typed and old pulls don't."""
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

    def move(bid, delta, oid=None):
        return dict(id=oid or 'mv' + bid, type='move', targets=[bid], vector=list(delta))

    def grow(bid, top, d, oid):
        """Stretch a box's top face by d (its stock height changes)."""
        return dict(id=oid, type='resize_stock', distance=d,
                    target=dict(face=dict(body=bid, normal=[0, 0, 1], point=[top[0], top[1], top[2]])))

    def zmax(sess, bid):
        return sess.model.world_shape(sess.model.body(bid)).BoundBox.ZMax

    def zmin_at(sess, bid, x, y):
        """Lowest solid z straight down a line through (x, y) from above: a pocket floor's height."""
        import Part
        import FreeCAD as App
        line = Part.makeLine(App.Vector(x, y, 500), App.Vector(x, y, -500))
        cut = sess.model.world_shape(sess.model.body(bid)).common(line)
        return max(v.Point.z for v in cut.Vertexes) if cut.Vertexes else None

    def oks(sess):
        return [e for e in sess.status() if e['status'] != 'ok']

    base = box('src', (0, 0, 0), (200, 100), 18) + box('tall', (300, 0, 0), (40, 40), 60)
    shape = [on_top('pr', 'src', (50, 50, 18), (40, 40))]
    to_tall = dict(normal=[0, 0, 1], point=[320, 20, 60], body='tall')
    s = Session(os.path.join(ctx.TESTDIR, 'linked-pull.FCStd'), fresh=True)
    fresh = None
    try:
        # 1. What the window sent before H600: a plain distance. The target grows and the piece stays put.
        plain = base + shape + [pull('pp', 'pr', 42)]
        s.sync(plain + [grow('tall', (320, 20, 60), 20, 'g1')])
        # from here on, the linked piece (src) and the mirror (tallm) change with the boards the ops name
        ctx.affected = ctx.affected | {'src', 'tallm'}
        ctx.check('linked pull: a typed or old pull stays a measurement', not oks(s) and abs(zmax(s, 'src') - 60) < 0.01,
                  (oks(s), zmax(s, 'src')))

        # 2. The same pull ended on the tall board's top: it follows a resize, a move, undo and redo.
        linked = base + shape + [pull('pp', 'pr', 42, to_tall)]
        s.sync(linked)
        ctx.check('linked pull: accepted and reaches the face', not oks(s) and abs(zmax(s, 'src') - 60) < 0.01,
                  (oks(s), zmax(s, 'src')))
        s.sync(linked + [grow('tall', (320, 20, 60), 20, 'g1')])
        ctx.check('linked pull: follows the target growing', not oks(s) and abs(zmax(s, 'src') - 80) < 0.01,
                  (oks(s), zmax(s, 'src')))
        moved = linked + [grow('tall', (320, 20, 60), 20, 'g1'), move('tall', (30, 0, 15))]
        s.sync(moved)
        ctx.check('linked pull: follows the target moving (only its height counts)',
                  not oks(s) and abs(zmax(s, 'src') - 95) < 0.01, (oks(s), zmax(s, 'src')))
        how, _ = s.sync(linked)
        ctx.check('linked pull: undo brings the end back', how.startswith('undid') and abs(zmax(s, 'src') - 60) < 0.01,
                  (how, zmax(s, 'src')))
        s.sync(moved)
        expected = (zmax(s, 'src'), round(s.model.world_shape(s.model.body('src')).Volume, 3))
        fresh = Session(os.path.join(ctx.TESTDIR, 'linked-pull-fresh.FCStd'), fresh=True)
        fresh.sync(moved)
        got = (zmax(fresh, 'src'), round(fresh.model.world_shape(fresh.model.body('src')).Volume, 3))
        ctx.check('linked pull: incremental result equals a fresh build', got == expected, (got, expected))
        fresh.close()
        fresh = None
        s.save()
        path = s.path
        s.close()
        s = Session(path)
        ctx.check('linked pull: reopen keeps the end', abs(zmax(s, 'src') - 95) < 0.01, zmax(s, 'src'))
        s.sync(moved + [move('tall', (0, 0, -5), 'mv2')])
        ctx.check('linked pull: still follows after reopening', not oks(s) and abs(zmax(s, 'src') - 90) < 0.01,
                  (oks(s), zmax(s, 'src')))

        # 3. A face of the target with the same direction appears lower (a pocket in its top): the end keeps the top.
        s.sync(linked)
        stepped = linked + [on_top('tr', 'tall', (320, 20, 60), (20, 20)), pull('tp', 'tr', -25)]
        s.sync(stepped + [grow('tall', (305, 5, 60), 10, 'g2')])
        ctx.check('linked pull: a new parallel face on the target is not taken instead',
                  not oks(s) and abs(zmax(s, 'src') - 70) < 0.01, (oks(s), zmax(s, 'src')))

        # 4. A cut ended on a lower board's top: negative direction follows too.
        low = box('low', (300, 200, 0), (40, 40), 10)
        cut = base + low + [on_top('cr', 'src', (150, 50, 18), (30, 30)),
                            pull('cp', 'cr', -8, dict(normal=[0, 0, 1], point=[320, 220, 10], body='low'))]
        s.sync(cut)
        ctx.check('linked cut: floor on the low board\'s top', not oks(s) and abs(zmin_at(s, 'src', 160, 60) - 10) < 0.01,
                  (oks(s), zmin_at(s, 'src', 160, 60)))
        s.sync(cut + [move('low', (0, 0, 4))])
        ctx.check('linked cut: floor follows the low board', not oks(s) and abs(zmin_at(s, 'src', 160, 60) - 14) < 0.01,
                  (oks(s), zmin_at(s, 'src', 160, 60)))

        # 5. A mirrored target: the end takes the mirror's face, and follows its source.
        mirrored = base + [dict(id='mir', type='mirror', targets=['tall'], new_ids=['tallm'],
                                plane=dict(normal=[1, 0, 0], point=[400, 0, 0]))] + shape + [
            pull('pp', 'pr', 42, dict(normal=[0, 0, 1], point=[480, 20, 60], body='tallm'))]
        s.sync(mirrored)
        ctx.check('linked pull: to a mirrored copy', not oks(s) and abs(zmax(s, 'src') - 60) < 0.01,
                  (oks(s), zmax(s, 'src')))
        s.sync(mirrored + [grow('tall', (320, 20, 60), 12, 'g3')])
        ctx.check('linked pull: follows the mirrored copy\'s source growing',
                  not oks(s) and abs(zmax(s, 'src') - 72) < 0.01, (oks(s), zmax(s, 'src')))

        # 6. Pushing the tied end again detaches it (I40); deleting the target keeps the last length.
        s.sync(linked + [dict(id='again', type='push_pull', distance=5,
                              target=dict(face=dict(body='src', normal=[0, 0, 1], point=[50, 50, 60])))])
        s.sync(linked + [dict(id='again', type='push_pull', distance=5,
                              target=dict(face=dict(body='src', normal=[0, 0, 1], point=[50, 50, 60]))),
                         grow('tall', (320, 20, 60), 20, 'g1')])
        ctx.check('linked pull: pushing the tied end again detaches it',
                  not oks(s) and abs(zmax(s, 'src') - 65) < 0.01, (oks(s), zmax(s, 'src')))
        s.sync(linked)
        ties = [t for t in s.model.wire_ties() if t['kind'] in ('pad_face', 'pocket_face', 'pocket_floor')]
        ctx.check('linked pull: reported as a live pad_face tie on the tall board\'s top',
                  [(t['kind'], t['board'], t['target_board'], round(t['target_face']['point'][2], 3)) for t in ties]
                  == [('pad_face', 'src', 'tall', 60.0)], ties)
        s.sync(linked + [dict(id='del', type='delete', targets=['tall'])])
        boards, _ = s.export(os.path.join(ctx.TESTDIR, 'linked-pull-out'), write_boards=True)
        broken = next(b for b in boards if b['id'] == 'src').get('broken_ties', [])
        ctx.check('linked pull: deleting the target reports the broken link (the window plays its breaking animation)',
                  [t['kind'] for t in broken] == ['pad_face'], broken)
        s.sync(linked + [dict(id='del', type='delete', targets=['tall']), move('src', (0, 10, 0), 'after')])
        ctx.check('linked pull: deleting the target keeps the last length and later edits',
                  not oks(s) and abs(zmax(s, 'src') - 60) < 0.01, (oks(s), zmax(s, 'src')))

        # 7. A real loop involving the linked pull is refused and the model before it survives:
        #    the tall board's top may not fit to the pull that already follows it.
        s.sync(linked)
        before = zmax(s, 'tall')
        loop = linked + [dict(id='lp', type='fit', body='tall', target_body='src', axis=2,
                              face=dict(normal=[0, 0, 1], point=[50, 50, 60]), fit_mode=0)]
        s.sync(loop)
        last = s.status()[-1]
        ctx.check('linked pull: a cycle is refused',
                  last['status'] == 'failed' and 'already follows' in last.get('message', ''),
                  last)
        ctx.check('linked pull: the model before the cycle survives',
                  abs(zmax(s, 'tall') - before) < 0.01 and abs(zmax(s, 'src') - 60) < 0.01, (zmax(s, 'tall'), zmax(s, 'src')))

        # 8. A named board that the end isn't on, or an unknown one, gives a plain measurement, never another board.
        wrong = base + box('other', (500, 0, 0), (40, 40), 60) + shape + [
            pull('pp', 'pr', 42, dict(normal=[0, 0, 1], point=[320, 20, 60], body='nope'))]
        s.sync(wrong + [grow('tall', (320, 20, 60), 20, 'g1')])
        ctx.check('linked pull: an unknown named board is never swapped for a coplanar one',
                  not oks(s) and abs(zmax(s, 'src') - 60) < 0.01, (oks(s), zmax(s, 'src')))
    finally:
        ctx.affected = ctx.affected - {'src', 'tallm'}
        s.close()
        if fresh:
            fresh.close()

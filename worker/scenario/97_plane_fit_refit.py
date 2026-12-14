"""T54: refit only changed inputs, including expression-driven stock and fitted targets."""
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

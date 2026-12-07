"""H346: a fit keeps following its target face after the face moves far and a cut adds a nearer parallel face."""
import os

from session import Session

requires = ()


def run(ctx):
    s = Session(os.path.join(ctx.TESTDIR, 'fit-target-refresh.FCStd'), fresh=True)
    try:
        def board(bid, z, size=(100, 100), depth=20):
            return [dict(id=bid + 'r', type='rect', plane=dict(normal=[0, 0, 1], origin=[0, 0, z]), size=list(size)),
                    dict(id=bid + 'p', type='new_board', target=dict(rect=bid + 'r'), distance=depth, body=bid)]
        # target stretches up to the ceiling's underside; the leg hangs from above and fits down to the target's top
        ops = board('ceil', 100) + board('target', 0) + board('leg', 500, (40, 20), 20)
        ops.append(dict(id='tfit', type='fit', body='target', target_body='ceil', axis=2,
                        face=dict(normal=[0, 0, -1], point=[0, 0, 100]), fit_mode=0))
        ops.append(dict(id='lfit', type='fit', body='leg', target_body='target', axis=2, reverse=True,
                        face=dict(normal=[0, 0, 1], point=[0, 0, 100]), fit_mode=0))
        s.sync(ops)
        ctx.check('fit refresh: built', all(e['status'] == 'ok' for e in s.status()), s.status())

        def box(body):
            return s.model.world_shape(s.model.body(body)).BoundBox
        ctx.check('fit refresh: leg reaches the target top', abs(box('leg').ZMin - 100) < 0.01, tuple((box('leg').ZMin, box('leg').ZMax)))
        move = dict(id='mv', type='move', targets=['ceil'], vector=[0, 0, 300])
        cut = [dict(id='cr', type='rect', plane=dict(on=dict(body='target', normal=[0, 0, 1], point=[10, 10, 400])), size=[20, 20]),
               dict(id='cp', type='push_pull', target=dict(rect='cr'), distance=-10)]
        with ctx.affects('target', 'leg'):
            s.sync(ops + [move] + cut)
        ctx.check('fit refresh: ops accepted', all(e['status'] == 'ok' for e in s.status()), s.status())
        ctx.check('fit refresh: target followed the ceiling', abs(box('target').ZMax - 400) < 0.01, box('target').ZMax)
        ctx.check('fit refresh: leg follows the moved face', abs(box('leg').ZMin - 400) < 0.01, box('leg').ZMin)
        tip = s.model.body('leg').Tip
        ctx.check('fit refresh: stored plane is the face used', abs(tip.SSTargetPoint.z - 400) < 0.01, tuple(tip.SSTargetPoint))
        # the other order: the cut is made first at the old height, then the face moves
        cut0 = [dict(id='cr0', type='rect', plane=dict(on=dict(body='target', normal=[0, 0, 1], point=[10, 10, 100])), size=[20, 20]),
                dict(id='cp0', type='push_pull', target=dict(rect='cr0'), distance=-10)]
        with ctx.affects('target', 'leg'):
            s.sync(ops + cut0 + [move])
        ctx.check('fit refresh: cut first, ops accepted', all(e['status'] == 'ok' for e in s.status()), s.status())
        ctx.check('fit refresh: cut first, leg follows the moved face', abs(box('leg').ZMin - 400) < 0.01, box('leg').ZMin)
    finally:
        s.close()

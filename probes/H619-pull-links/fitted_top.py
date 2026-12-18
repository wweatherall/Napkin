"""A fitted board's other face pushed to another board's face, tied (to_face), with and without a share (H619).
Run: python3 tools/freecad_probe.py probes/H619-pull-links/fitted_top.py"""
import os, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "worker"))
from session import Session
from object_properties import inspect

def box(bid, origin, size, h):
    return [dict(id=bid + 'r', type='rect', plane=dict(normal=[0, 0, 1], origin=list(origin)), corner=[0, 0], size=list(size)),
            dict(id=bid + 'p', type='new_board', target=dict(rect=bid + 'r'), distance=h, body=bid)]

ops = box('b1', (0, 0, 0), (100, 50), 20) + box('b2', (300, 0, 0), (50, 50), 200) + box('b3', (0, 0, 100), (100, 50), 20)
fit = dict(id='ft1', type='fit', body='b1', axis=0, target_body='b2', face=dict(normal=[-1, 0, 0], point=[300, 25, 10]),
           fit_mode=0, reverse=False)
for factor in (1.0, 0.5):
    s = Session(os.path.join(tempfile.mkdtemp(prefix='h619-'), 'm.FCStd'), fresh=True)
    tf = dict(body='b3', normal=[0, 0, -1], point=[50, 25, 100])
    if factor != 1.0: tf['factor'] = factor
    up = dict(id='pp1', type='push_pull', distance=80.0 * factor,
              target=dict(face=dict(body='b1', normal=[0, 0, 1], point=[150, 25, 20])), to_face=tf)
    s.sync(ops + [fit, up])
    print('FACTOR', factor, [(e['id'], e['status'], e.get('error', '')) for e in s.status()][-2:], flush=True)
    bb = s.model.world_shape(s.model.body('b1')).BoundBox
    print('  B1', round(bb.XMax, 3), round(bb.ZMax, 3), flush=True)
    s.sync(ops + [fit, up, dict(id='m1', type='move', targets=['b3'], vector=[0, 0, 40]),
                  dict(id='m2', type='move', targets=['b2'], vector=[50, 0, 0])])
    bb = s.model.world_shape(s.model.body('b1')).BoundBox
    print('  AFTER MOVES', round(bb.XMax, 3), round(bb.ZMax, 3), [(e['id'], e['status'], e.get('error', '')) for e in s.status()][-2:], flush=True)
    for sec in inspect(s.model, 'b1')['summary']['values']:
        for f in sec['fields']:
            if 'link' in f:
                print('  FIELD', f['key'], round(f['value'], 3), f.get('source'), f['edit'], flush=True)
sys.stdout.flush(); os._exit(0)

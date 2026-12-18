"""Can a whole stock face be pushed a share of the way to another board's face and stay linked? (H619)
Run: python3 tools/freecad_probe.py probes/H619-pull-links/whole_face_share.py"""
import os, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "worker"))
from session import Session
from object_properties import inspect

def box(bid, origin, size, h):
    return [dict(id=bid + 'r', type='rect', plane=dict(normal=[0, 0, 1], origin=list(origin)), corner=[0, 0], size=list(size)),
            dict(id=bid + 'p', type='new_board', target=dict(rect=bid + 'r'), distance=h, body=bid)]

s = Session(os.path.join(tempfile.mkdtemp(prefix='h619-'), 'm.FCStd'), fresh=True)
ops = box('b1', (0, 0, 0), (100, 50), 20) + box('b2', (300, 0, 0), (50, 50), 20)
for name, d, extra in (("pull +X", 100, {}), ("fit-like", 200, {})):
    pass
op = dict(id='pp1', type='push_pull', distance=100.0,
          target=dict(face=dict(body='b1', normal=[1, 0, 0], point=[100, 25, 10])),
          to_face=dict(body='b2', normal=[-1, 0, 0], point=[300, 25, 10], factor=0.5))
s.sync(ops + [op])
print('STATUS', [(e['id'], e['status'], e.get('error', '')) for e in s.status()][-1], flush=True)
bb = s.model.world_shape(s.model.body('b1')).BoundBox
print('B1 XMAX', bb.XMax, flush=True)
s.sync(ops + [op, dict(id='m1', type='move', targets=['b2'], vector=[100, 0, 0])])
bb = s.model.world_shape(s.model.body('b1')).BoundBox
print('AFTER MOVE B1 XMAX', bb.XMax, [(e['id'], e['status'], e.get('error', '')) for e in s.status()][-1], flush=True)
snap = inspect(s.model, 'b1')
for sec in snap['summary']['values']:
    for f in sec['fields']:
        if 'link' in f or 'length' in f['key'] or 'depth' in f['key']:
            print('FIELD', f['key'], f['value'], f.get('source'), 'link' in f, flush=True)
sys.stdout.flush(); os._exit(0)

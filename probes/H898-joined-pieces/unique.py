# runner: freecadcmd
"""H898: a copy of a joined board, before and after Make unique: whose hub does a typed radius change?"""
import sys, tempfile, os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'worker'))
sys.dont_write_bytecode = True
import test_load  # noqa: F401
from session import Session
from object_properties import inspect

UP = [0, 0, 1]
ops = [{'id': 'ar', 'type': 'rect', 'plane': {'normal': UP, 'origin': [5, -5, 0]}, 'size': [60, 10]},
       {'id': 'ap', 'type': 'new_board', 'target': {'rect': 'ar'}, 'distance': 4, 'body': 'b1'},
       {'id': 'hc', 'type': 'circle', 'radius': 12, 'plane': {'normal': UP, 'origin': [0, 0, 0]}},
       {'id': 'hp', 'type': 'new_board', 'target': {'rect': 'hc'}, 'distance': 10, 'body': 'b2'},
       {'id': 'u', 'type': 'solid', 'kind': 'union', 'targets': ['b1', 'b2']},
       {'id': 'm', 'type': 'move', 'targets': ['b1'], 'vector': [0, 100, 0], 'copy': True, 'new_ids': ['b7']}]
for name, extra in (('linked', []), ('unique', [{'id': 'mu', 'type': 'make_unique', 'targets': ['b7']}])):
    s = Session(os.path.join(tempfile.mkdtemp(), name + '.FCStd'), fresh=True)
    s.sync(ops + extra)
    vol = lambda b: round(s.model.world_shape(s.model.body(b)).Volume, 2)
    view = inspect(s.model, 'b7')['summary']
    field = next((f for v in view['values'] if v['key'].startswith('piece') for f in v['fields'] if f['label'] == 'Radius'), None)
    print('== heads', [v.get('heading') for v in view['values'] if v.get('heading')], flush=True)
    print('==', name, [x['status'] for x in s.status() if x['status'] != 'ok'], vol('b1'), vol('b7'), field and field['value'],
          view.get('shared'), flush=True)
    if field:
        e = field['edit']
        s.sync(ops + extra + [dict(id='e', type='property_edit', body='b7', object=e['object'], property=e['property'],
                                   value='14 mm', mode='value', expected=e['expected'])])
        print('==', name, 'typed on w2:', s.status()[-1], vol('b1'), vol('b7'), flush=True)
    s.close()
s = Session(os.path.join(tempfile.mkdtemp(), 'l.FCStd'), fresh=True)
s.sync(ops + [{'id': 'mu', 'type': 'make_unique', 'targets': ['b7']}])
for o in s.doc.findObjects(Type='PartDesign::Body'):
    print('== body', o.Name, repr(o.Label), getattr(o, 'BodyId', None), getattr(o, 'SSRole', None), flush=True)
s.close()

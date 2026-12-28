"""H898: what a Union leaves, and what resizing a joined piece does. tools/RUN_ONE_TEST.sh probes/H898-joined-pieces/probe.py"""
# runner: freecadcmd
import os, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'worker'))
sys.dont_write_bytecode = True
import test_load  # noqa: F401
from session import Session
from object_properties import inspect

UP = [0, 0, 1]
def box(i, body, x, y, w, d, h, z=0):
    return [{'id': i + 'r', 'type': 'rect', 'plane': {'normal': UP, 'origin': [x, y, z]}, 'size': [w, d]},
            {'id': i + 'p', 'type': 'new_board', 'target': {'rect': i + 'r'}, 'distance': h, 'body': body}]
def disc(i, body, x, y, r, h):
    return [{'id': i + 'c', 'type': 'circle', 'radius': r, 'plane': {'normal': UP, 'origin': [x, y, 0]}},
            {'id': i + 'p', 'type': 'new_board', 'target': {'rect': i + 'c'}, 'distance': h, 'body': body}]
folder = tempfile.mkdtemp(prefix='h898-')
n = [0]
def run(name, ops, body, piece_title, label, value):
    s = Session(os.path.join(folder, name + '.FCStd'), fresh=True)
    s.sync(ops)
    print('==', name, 'build', [x['status'] for x in s.status() if x['status'] != 'ok'], flush=True)
    view = inspect(s.model, body)['summary']['values']
    heading = None
    for v in view:
        heading = v.get('heading', heading)
        print('  ', heading, '|', v['key'], v.get('title'), [(f['label'], f['value']) for f in v['fields']])
    heading = None
    for v in view:
        heading = v.get('heading', heading)
        if heading == piece_title:
            f = next((f for f in v['fields'] if f['label'] == label and f['edit']), None)
            if f:
                e = f['edit']
                before = s.model.world_shape(s.model.body(body))
                s.sync(ops + [dict(id='e', type='property_edit', body=body, object=e['object'], property=e['property'],
                                   value=value, mode='value', expected=e['expected'])])
                after = s.model.world_shape(s.model.body(body))
                print('  edit', label, value, '->', s.status()[-1], 'vol', before.Volume, '->', after.Volume,
                      len(after.Solids), flush=True)
                break
    s.close()

hub = disc('h', 'hub', 0, 0, 12, 10)
wings = box('a', 'w1', 5, -5, 60, 10, 4) + box('b', 'w2', -65, -5, 60, 10, 4)
union = lambda i, *t: {'id': i, 'type': 'solid', 'kind': 'union', 'targets': list(t)}
run('apart', wings + hub + [union('u', 'w1', 'w2', 'hub')], 'w1', 'Cylinder', 'Radius', '3 mm')
run('nested', wings + hub + [union('u', 'w1', 'hub'), union('v', 'w2', 'w1')], 'w2', 'Cylinder', 'Radius', '14 mm')
run('copies', disc('h', 'hub', 0, 0, 12, 10) + box('a', 'w1', 5, -5, 60, 10, 4)
    + [{'id': 'm', 'type': 'move', 'targets': ['hub'], 'vector': [100, 0, 0], 'copy': True, 'new_ids': ['hub2']},
       union('u', 'w1', 'hub')], 'w1', 'Cylinder', 'Radius', '14 mm')
for kind in ('subtract', 'intersect'):
    run(kind, box('a', 'w1', -30, -5, 60, 10, 4) + hub + [{'id': 'u', 'type': 'solid', 'kind': kind,
        'targets': ['hub', 'w1'] if kind == 'subtract' else ['w1', 'hub']}], 'w1', 'Cylinder', 'Radius', '3 mm')
# a row's copy, a rounding after the Union, and a Subtract that cuts a hole
run('row', disc('h', 'hub', 0, 0, 12, 10) + box('a', 'w1', 5, -5, 60, 10, 4)
    + [{'id': 'm', 'type': 'move', 'targets': ['hub'], 'vector': [0, 100, 0], 'copy': True, 'count': 3, 'new_ids': ['hub2', 'hub3', 'hub4']},
       union('u', 'w1', 'hub')], 'w1', 'Cylinder', 'Radius', '14 mm')
run('rounded', wings + hub + [union('u', 'w1', 'w2', 'hub'),
    {'id': 'f', 'type': 'fillet', 'radius': 1, 'targets': [{'body': 'w1', 'a': [65, -5, 0], 'b': [65, -5, 4]}]}],
    'w1', 'Cylinder', 'Radius', '14 mm')
run('hole', box('a', 'w1', -30, -10, 60, 20, 4) + disc('h', 'hub', 0, 0, 4, 10)
    + [{'id': 'u', 'type': 'solid', 'kind': 'subtract', 'targets': ['hub', 'w1']}], 'w1', 'Cylinder', 'Radius', '6 mm')
X = (144 - 25) ** 0.5      # where the hub meets the wing's side: this edge moves with the radius
run('rounded_moving', wings + hub + [union('u', 'w1', 'w2', 'hub'),
    {'id': 'f', 'type': 'fillet', 'radius': 1, 'targets': [{'body': 'w1', 'a': [X, 5, 0], 'b': [X, 5, 4]}]}],
    'w1', 'Cylinder', 'Radius', '14 mm')
run('rounded_width', wings + hub + [union('u', 'w1', 'w2', 'hub'),
    {'id': 'f', 'type': 'fillet', 'radius': 1, 'targets': [{'body': 'w1', 'a': [-65, 5, 0], 'b': [-65, 5, 4]}]}],
    'w1', 'Rectangular board', 'Width', '14 mm')
# the other Union path: a board inside a component, so the result stands on a Part::MultiFuse, not a Boolean step
run('component', box('a', 'a', 0, 0, 40, 20, 4) + box('far', 'far', 200, 0, 20, 20, 4) + [union('g', 'a', 'far')]
    + disc('h', 'hub', 40, 10, 8, 10) + [union('u', 'a', 'hub')], 'a', 'Cylinder', 'Radius', '9 mm')

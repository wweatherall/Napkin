"""Changing the picks of a native step through Properties (T677)."""
import os
import sys
import tempfile
from math import isclose
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
import test_load  # Configure the FreeCAD test runtime before loading worker modules.
from session import Session
from object_properties import inspect
passed = 0

def check(name, cond):
    global passed
    if not cond:
        print('FAIL ' + name, flush=True)
    assert cond, name
    passed += 1
    print('PASS ' + name, flush=True)

folder = os.environ.get('TESTDIR') or tempfile.mkdtemp(prefix='shop-edge-edit-')
os.makedirs(folder, exist_ok=True)


def added_edges_survive_reopen_and_a_resize():
    from export import edge_preview, fillets_of

    path = os.path.join(folder, 'edge-edit.FCStd')
    session = Session(path, fresh=True)
    front = dict(body='b1', a=[0, 0, 20], b=[100, 0, 20])
    back = dict(body='b1', a=[0, 50, 20], b=[100, 50, 20])
    bottom = dict(body='b1', a=[0, 0, 0], b=[100, 0, 0])
    actions = [
        dict(id='r1', type='rect', plane=dict(normal=[0, 0, 1], origin=[0, 0, 0]), size=[100, 50]),
        dict(id='pp1', type='new_board', target=dict(rect='r1'), distance=20, body='b1'),
        dict(id='f', type='fillet', radius=3, targets=[front]),
        dict(id='c', type='chamfer', size=2, targets=[bottom])]
    session.sync(actions)
    values = inspect(session.model, 'b1')['summary']['values']
    step = next(v['edge_step'] for v in values if v['key'] == 'fillet1')
    change = dict(id='add', type='change_edges', body='b1', object=step['feature'], of=step['made_by'],
                  targets=[front, back])
    preview = edge_preview(session.model, change, folder)
    check('T677 the step shows its own edge on the unrounded board',
          len(preview['picked']) == 1 and sorted(preview['picked'][0]) == [front['a'], front['b']])
    original = session.model.doc.getObject(step['feature'])
    actions.append(change)
    session.sync(actions)
    check('T677 an edit keeps both steps', session.status()[-1]['status'] == 'ok'
          and session.model.doc.getObject(step['feature']) == original and len(original.Base[1]) == 2
          and original.Radius.Value == 3 and len(session.model.body('b1').Tip.Base[1]) == 1)
    session.save(folder)
    session.close()
    session = Session(path)
    values = inspect(session.model, 'b1')['summary']['values']
    field = next(f for v in values if v['key'] == 'shape' for f in v['fields'] if f['label'] == 'Length')
    resize = dict(id='size', type='property_edit', body='b1', mode='value', value='120 mm',
                  object=field['edit']['object'], property=field['edit']['property'])
    actions.append(resize)
    session.sync(actions)
    def edges():
        return fillets_of(session.model, session.model.body('b1'))

    cuts = edges()
    check('added_edges_survive_reopen_and_a_resize', session.status()[-1]['status'] == 'ok'
          and sorted((c['kind'], c['a'][1], c['a'][2]) for c in cuts)
          == [('chamfer', 0, 0), ('fillet', 0, 20), ('fillet', 50, 20)]
          and all(isclose(abs(c['a'][0] - c['b'][0]), 120) for c in cuts))
    for name, targets, reason in [('empty', [], 'Delete'), ('overlap', [front, bottom], 'Chamfer')]:
        picks = [dict(edge, b=[120, *edge['b'][1:]]) for edge in targets]
        session.sync(actions + [dict(change, id=name, targets=picks)])
        status = session.status()[-1]
        check('T677 ' + name + ' keeps the previous picks', status['status'] == 'failed'
              and reason in status['message'] and edges() == cuts)
    session.close()


def added_edges_keep_both_sizes_the_right_way_round():
    """FreeCAD measures a two-size chamfer from a face of its own choosing, and one step holds one direction."""
    front, back, bottom = (dict(body='b1', a=[0, y, z], b=[100, y, z]) for y, z in ((0, 20), (60, 20), (0, 0)))
    board = [dict(id='r1', type='rect', plane=dict(normal=[0, 0, 1], origin=[0, 0, 0]), size=[100, 60]),
             dict(id='pp1', type='new_board', target=dict(rect='r1'), distance=20, body='b1')]
    for flip in (False, True):
        for sizes in (dict(kind='distances', size=8, size2=2), dict(kind='angle', size=4, size2=30), dict(size=3)):
            def tool(*targets):
                return dict(id='c', type='chamfer', targets=list(targets), **sizes, **({'flip': flip} if 'kind' in sizes else {}))

            def volume(session):
                return session.model.world_shape(session.model.body('b1')).Volume

            session = Session('', fresh=True)
            session.sync(board + [tool(front)])
            alone = volume(session)
            values = inspect(session.model, 'b1')['summary']['values']
            step = next(v['edge_step'] for v in values if 'edge_step' in v)
            change = dict(id='ce', type='change_edges', body='b1', object=step['feature'], of=step['made_by'])
            name = '%s%s' % (sizes.get('kind', 'equal'), ' flipped' if flip else '')
            session.sync(board + [tool(front), dict(change, targets=[front, back])])
            got = session.model.world_shape(session.model.body('b1'))
            status = session.status()[-1]
            session.sync(board + [tool(front, back)])
            want = session.model.world_shape(session.model.body('b1'))
            check('T677 %s: an added edge is cut as the Chamfer tool cuts it' % name, status['status'] == 'ok'
                  and got.cut(want).Volume + want.cut(got).Volume < 1e-3)
            session.sync(board + [tool(front), dict(change, targets=[front, bottom])])
            status = session.status()[-1]
            if 'kind' not in sizes:
                check('T677 equal: any edge can be added', status['status'] == 'ok')
            else:
                check('T677 %s: an edge that would swap the sizes is refused' % name, status['status'] == 'failed'
                      and 'Chamfer tool' in status['message'] and status.get('blocked_targets') == [1]
                      and isclose(volume(session), alone))
            session.close()


added_edges_survive_reopen_and_a_resize()
added_edges_keep_both_sizes_the_right_way_round()

print('CHANGE EDGES TESTS: %d passed, 0 failed' % passed)

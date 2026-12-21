"""Two tape references follow the new sketch on Make Unique or the surviving copy on owner deletion."""
from pathlib import Path

from object_properties import inspect
from scenario.context import ok
from session import Session

requires = ()


def board(name, x, y, length):
    return [dict(id=name + 'r', type='rect', plane=dict(normal=[0, 0, 1], origin=[x, y, 0]), size=[length, 80]),
            dict(id=name + 'p', type='new_board', target=dict(rect=name + 'r'), distance=18, body=name)]


def run(ctx):
    s = Session(str(Path(ctx.S.path).with_name('formula-unique.FCStd')), fresh=True)

    def width(bid):
        return s.model.world_shape(s.model.body(bid)).BoundBox.XLength

    try:
        with ctx.model('formula unique'):
            ops = board('A', 0, 0, 200) + board('B', 300, 0, 40) + board('C', 0, 200, 60)
            s.sync(ops)
            obj, field = next((o['name'], f) for o in inspect(s.model, 'C', applied=s.applied)['objects']
                              for f in o['fields'] if f['path'] == 'Constraints.Length')
            edit = dict(type='property_edit', body='C', object=obj, property=field['path'],
                        expected=dict(value=field['value'], expression=field['expression']))
            for name, a, b in [('TapeGap', 200, 300), ('TapeSpan', 0, 300)]:
                ops.append(dict(edit, id='set' + name, mode='token', token=name, value='',
                                tape=dict(a=dict(body='A', point=[a, 0, 18]), b=dict(body='B', point=[b, 0, 18]))))
            ops += [dict(edit, id='formula', mode='expression', value='TapeSpan.Distance / 2 - TapeGap.Distance'),
                    dict(id='copy', type='move', targets=['C'], vector=[0, 150, 0], copy=True, new_ids=['D'])]
            s.sync(ops)
            ctx.check('both boards start at 150 - 100', abs(width('C') - 50) < .01 and abs(width('D') - 50) < .01)
            for action, owner in [('make_unique', 'C'), ('delete', 'D')]:
                changed = ops + [dict(id=action, type=action, targets=['C']),
                                 dict(id='shift', type='move', targets=['B'], vector=[20, 0, 0])]
                with ctx.affects(owner):
                    s.sync(changed)
                ctx.check(action + ': accepted', *ok(s.status(), len(changed))[1:])
                links = inspect(s.model, owner, applied=s.applied)['summary'].get('tape_links', [])
                ctx.check(action + ': both references follow the owner',
                          sorted(l['reference'] for l in links) == ['TapeGap', 'TapeSpan'], links)
                ctx.check(action + ': new width is 160 - 120', abs(width(owner) - 40) < .01, width(owner))
                if action == 'make_unique':
                    ctx.check('independent copy keeps its number', abs(width('D') - 50) < .01, width('D'))
                with ctx.affects(owner):
                    s.sync(ops)
    finally:
        s.close()

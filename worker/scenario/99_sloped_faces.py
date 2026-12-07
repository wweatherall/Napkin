"""H350: Circle and Push/Pull on a sloped (30 degree) face and on an oblique (45 degree in plan) side of PartDesign boards."""
import math
import FreeCAD as App
from scenario.context import face, ok, only

requires = ()
S30, C30 = math.sin(math.radians(30)), math.cos(math.radians(30))
RISE = 300 * math.tan(math.radians(30))


def run(ctx):
    def lines(points, rid, normal):
        out = []
        for i, (a, b) in enumerate(zip(points, points[1:])):
            op = dict(id='%s%d' % (rid, i), type='line', plane={'origin': a, 'normal': list(normal)}, end=b)
            if i == len(points) - 2:
                op['outline'] = points[:-1]
            out.append(op)
        return out

    # A wedge: 300 long, 100 wide, 50 high at the low end, its top cut to 30 degrees.
    wedge_pts = [[800, 0, 0], [1100, 0, 0], [1100, 0, 50], [800, 0, 50 + RISE], [800, 0, 0]]
    wedge = lines(wedge_pts, 'w', (0, 1, 0))
    wedge += [dict(id='wp', type='new_board', target={'rect': 'w3'}, distance=100, body='wedge')]
    slope = (S30, 0, C30)
    centre = [950, 50, 50 + RISE - 150 * math.tan(math.radians(30))]

    ctx.step('a wedge board with a 30 degree top', ctx.FIX + wedge, lambda st, a, b: [
        ok(st, 5), only(a, b, {'wedge'}),
        ('wedge volume', abs(b['boards']['wedge']['vol'] - (300 * 50 + 150 * RISE) * 100) < 0.5, b['boards'].get('wedge'))])

    def hole(radius, depth, rid='sc'):
        return wedge + [dict(id=rid, type='circle', plane={'on': face('wedge', slope, centre)}, radius=radius),
                        dict(id=rid + '_push', type='push_pull', target={'rect': rid}, distance=depth)]

    def drawn_radius(name):
        sk = ctx.S.model.rect_obj(name)
        return sk.Geometry[0].Radius if sk is not None and sk.Geometry else None

    def circle_checks(radius, depth, sign):
        def checks(st, a, b):
            v0 = a['boards'].get('wedge', {}).get('vol', 0)
            vol = (ctx.S.model.world_shape(ctx.S.model.body('wedge')).Volume)
            return [ok(st, 7), only(a, b, {'wedge'}),
                    ('sketch radius is the typed radius', abs((drawn_radius('sc') or 0) - radius) < 0.01, drawn_radius('sc')),
                    ('volume changed by the exact cylinder along the face normal',
                     abs(abs(vol - ctx.wedge_vol) - math.pi * radius ** 2 * abs(depth)) < 0.02 * math.pi * radius ** 2 + 0.5, (vol, ctx.wedge_vol))]
        return checks

    ctx.S.sync(ctx.FIX + wedge)
    ctx.wedge_vol = ctx.S.model.world_shape(ctx.S.model.body('wedge')).Volume
    ctx.S.sync(ctx.FIX)
    ctx.step('circle on the slope, pushed in 30', ctx.FIX + hole(12, -30), circle_checks(12, -30, -1))
    ctx.step('circle on the slope, pulled out 20', ctx.FIX + hole(12, 20), circle_checks(12, 20, 1))

    def hole_edge_radii(name='wedge'):
        sh = ctx.S.model.world_shape(ctx.S.model.body(name))
        return sorted(round(e.Curve.Radius, 3) for e in sh.Edges if e.Curve.__class__.__name__ == 'Circle')
    ctx.S.sync(ctx.FIX + hole(12, -30))
    radii = hole_edge_radii()
    ctx.check('the cut leaves circular edges of the typed radius', radii and all(abs(r - 12) < 0.01 for r in radii), radii)
    ctx.S.sync(ctx.FIX)

    # A board with an oblique side: a parallelogram in plan, its right side at 45 degrees.
    plan = [[800, 300, 0], [1000, 300, 0], [1100, 400, 0], [900, 400, 0], [800, 300, 0]]
    para = lines(plan, 'q', (0, 0, 1)) + [dict(id='qp', type='new_board', target={'rect': 'q3'}, distance=30, body='para')]
    side_n = (1 / math.sqrt(2), -1 / math.sqrt(2), 0)
    side_pt = [1050, 350, 15]

    def side_push(distance):
        return para + [dict(id='sp', type='push_pull', target={'face': face('para', side_n, side_pt)}, distance=distance)]

    def side_checks(distance):
        def checks(st, a, b):
            v0 = a['boards']['para']['vol'] if 'para' in a['boards'] else None
            sh = ctx.S.model.world_shape(ctx.S.model.body('para'))
            # the side face's area is 100*sqrt(2) * 30 mm; the move is along its normal
            # Pulling out adds the whole prism; pushing in cuts only what is inside the board: the prism spills
            # past the obtuse corner by a right triangle d*d/2 (checked by hand: a 45 degree plan).
            expect = ctx.para_vol + 100 * math.sqrt(2) * 30 * distance + (30 * distance ** 2 / 2 if distance < 0 else 0)
            return [ok(st, 6), only(a, b, {'para'}),
                    ('volume changed by face area times distance', abs(sh.Volume - expect) < 0.5, (sh.Volume, expect))]
        return checks

    ctx.S.sync(ctx.FIX + para)
    ctx.para_vol = ctx.S.model.world_shape(ctx.S.model.body('para')).Volume
    ctx.S.sync(ctx.FIX)
    for d in (25, -25):
        ctx.step('push/pull the oblique side %s' % d, ctx.FIX + side_push(d), side_checks(d))

    # What the window sends: a point from its mesh a few micrometres off the exact plane and a normal rounded to
    # three decimals. FreeCAD must find the face and put the circle exactly on it.
    off = [centre[0], centre[1], centre[2] - 0.005]
    window = wedge + [dict(id='wc', type='circle', plane={'on': face('wedge', (0.5, 0.0, 0.866), off)}, radius=12),
                      dict(id='wc_push', type='push_pull', target={'rect': 'wc'}, distance=-30)]

    def exact(st, a, b):
        vol = ctx.S.model.world_shape(ctx.S.model.body('wedge')).Volume
        sk = ctx.S.model.rect_obj('wc')
        n = sk.getGlobalPlacement().Rotation.multVec(App.Vector(0, 0, 1))
        return [ok(st, 7), only(a, b, {'wedge'}),
                ('cylinder removed along the face normal', abs((ctx.wedge_vol - vol) - math.pi * 144 * 30) < 0.5, (ctx.wedge_vol, vol)),
                ('the sketch plane is the face plane', abs(abs(n.dot(App.Vector(S30, 0, C30))) - 1) < 1e-9, n)]
    ctx.step('a window-style pick (5 um off, rounded normal) on the slope', ctx.FIX + window, exact)
